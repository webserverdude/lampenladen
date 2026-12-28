#!/usr/bin/env bash
# Prepares a fresh Ubuntu VM for the lampenladen demo: distro packages and
# rootless Docker with the slirp4netns port driver.
#
# Usage: ./setup-host.sh           set up this VM for the current user
#        ./setup-host.sh --check   report what is missing, change nothing
#
# Run it as the normal user that will own the shop, not with sudo. Steps that
# need root call sudo, which asks for the password itself. Every command that
# changes something is printed first. The first failure stops the script. It is
# safe to run again: finished steps are skipped.
#
# It never adds anyone to the docker group: members of that group are
# effectively root, and rootless Docker does not need it.
set -Eeuo pipefail

PACKAGES=(docker.io docker-compose-v2 docker-buildx rootlesskit slirp4netns uidmap gitleaks)
ROOTFUL_UNITS=(docker.service docker.socket containerd.service)
MODULE=nf_tables
MODULE_FILE=/etc/modules-load.d/lampenladen.conf
# Ubuntu ships the rootless scripts here, outside PATH.
CONTRIB=/usr/share/docker.io/contrib

ME=$(id -un)
MY_UID=$(id -u)
UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
UNIT_FILE="$UNIT_DIR/docker.service"
OVERRIDE_FILE="$UNIT_DIR/docker.service.d/override.conf"
SOCKET="unix:///run/user/$MY_UID/docker.sock"
NET_LINE='Environment="DOCKERD_ROOTLESS_ROOTLESSKIT_NET=slirp4netns"'
PORT_LINE='Environment="DOCKERD_ROOTLESS_ROOTLESSKIT_PORT_DRIVER=slirp4netns"'

# --- output and error handling ---------------------------------------------

step() { printf '\n== %s\n' "$*"; }
skip() { printf '   already done: %s\n' "$*"; }
warn() { printf 'WARNING: %s\n' "$*" >&2; }
die() { printf '\nERROR: %s\nStopped. Fix the problem and run the script again.\n' "$*" >&2; exit 1; }
trap 'printf "\nERROR: line %s failed: %s\n" "$LINENO" "$BASH_COMMAND" >&2' ERR

# Print a command, run it, stop if it fails. Its own output stays visible.
run() {
  local arg line="+" code=0
  for arg in "$@"; do
    if [[ $arg =~ ^[A-Za-z0-9_./:=@%+,-]+$ ]]; then line+=" $arg"; else line+=" ${arg@Q}"; fi
  done
  printf '%s\n' "$line"
  "$@" || code=$?
  if ((code)); then die "command failed with exit code $code: ${line#+ }"; fi
}

# Print and create a file of the current user. Reads the content from stdin.
write_file() {
  local content
  content=$(cat)
  printf '+ write %s:\n' "$1"
  printf '%s\n' "$content" | sed 's/^/    /'
  mkdir -p "$(dirname "$1")"
  printf '%s\n' "$content" > "$1"
}

# --- state checks, read-only, shared by both modes -------------------------

is_ubuntu() { grep -qsx 'ID=ubuntu' /etc/os-release; }
user_session_works() {
  systemctl --user show-environment > /dev/null 2>&1 && systemctl --user cat dbus.socket > /dev/null 2>&1
}
package_installed() { [[ $(dpkg-query -W -f='${db:Status-Status}' "$1" 2> /dev/null || true) == installed ]]; }
unit_masked() { [[ $(systemctl is-enabled "$1" 2> /dev/null || true) == masked ]]; }
unit_stopped() { ! systemctl is-active --quiet "$1" 2> /dev/null; }
module_loaded() {
  grep -q "^$MODULE " /proc/modules || grep -qs "/$MODULE\.ko" "/lib/modules/$(uname -r)/modules.builtin"
}
module_persistent() { grep -qsx "$MODULE" /etc/modules-load.d/*.conf; }
linger_enabled() { [[ $(loginctl show-user "$ME" -p Linger --value 2> /dev/null || true) == yes ]]; }
has_subids() { grep -qs "^$ME:" /etc/subuid && grep -qs "^$ME:" /etc/subgid; }
unit_present() { grep -qsF "ExecStart=$CONTRIB/dockerd-rootless.sh" "$UNIT_FILE"; }
override_present() { grep -qsxF "$NET_LINE" "$OVERRIDE_FILE" && grep -qsxF "$PORT_LINE" "$OVERRIDE_FILE"; }
service_enabled() { systemctl --user is-enabled --quiet docker.service 2> /dev/null; }
# Looks at the running process: a changed file has no effect before a restart.
service_running_with_drivers() {
  local process
  systemctl --user is-active --quiet docker.service 2> /dev/null || return 1
  process=$(pgrep -u "$MY_UID" -x -a rootlesskit || true)
  [[ $process == *--net=slirp4netns* && $process == *--port-driver=slirp4netns* ]]
}
context_host() { docker context inspect rootless -f '{{.Endpoints.docker.Host}}' 2> /dev/null || true; }
context_selected() { [[ $(docker context show 2> /dev/null || true) == rootless ]]; }
daemon_answers_rootless() {
  [[ $(docker --context rootless info -f '{{json .SecurityOptions}}' 2> /dev/null || true) == *name=rootless* ]]
}
in_docker_group() { [[ " $(id -nG "$ME") " == *" docker "* ]]; }

# --- check mode -------------------------------------------------------------

MISSING=0
report() {  # description, then the check to run
  local text=$1
  shift
  if "$@"; then
    printf '  ok       %s\n' "$text"
  else
    printf '  MISSING  %s\n' "$text"
    MISSING=$((MISSING + 1))
  fi
}
context_correct() { [[ $(context_host) == "$SOCKET" ]]; }
not_in_docker_group() { ! in_docker_group; }

check_all() {
  local name
  printf 'Checking this machine for user %s:\n' "$ME"
  report "operating system is Ubuntu" is_ubuntu
  report "systemd user session with D-Bus" user_session_works
  for name in "${PACKAGES[@]}"; do report "package $name" package_installed "$name"; done
  for name in "${ROOTFUL_UNITS[@]}"; do
    report "rootful $name is masked" unit_masked "$name"
    report "rootful $name is not running" unit_stopped "$name"
  done
  report "kernel module $MODULE is loaded" module_loaded
  report "kernel module $MODULE is loaded at boot" module_persistent
  report "linger is enabled for $ME" linger_enabled
  report "subordinate user and group IDs for $ME" has_subids
  report "$ME is not in the docker group" not_in_docker_group
  report "rootless Docker user service is installed" unit_present
  report "slirp4netns is set as network and port driver" override_present
  report "rootless Docker user service is enabled" service_enabled
  report "rootless Docker runs with the slirp4netns drivers" service_running_with_drivers
  report "Docker context \"rootless\" points to $SOCKET" context_correct
  report "Docker context \"rootless\" is selected" context_selected
  report "Docker daemon answers and is rootless" daemon_answers_rootless
  if ((MISSING)); then
    printf '\n%s check(s) failed.\n' "$MISSING"
    return 1
  fi
  printf '\nAll checks passed.\n'
}

# --- setup steps ------------------------------------------------------------

preflight() {
  local unit
  step "Check that this machine can be set up (changes nothing)"
  is_ubuntu || die "this script supports Ubuntu only"
  grep -qsx 'VERSION_ID="26.04"' /etc/os-release || warn "written for Ubuntu 26.04; other versions are untested"
  command -v sudo > /dev/null || die "sudo is not installed"
  user_session_works || die "no systemd user session with D-Bus for $ME.
Log in directly as $ME (console or SSH), not through su or sudo. If that does
not help, install the package dbus-user-session and log in again."
  has_subids || die "$ME has no entry in /etc/subuid and /etc/subgid, which rootless containers need"
  # Do not stop a Docker that somebody may be using. A fresh VM has none.
  for unit in "${ROOTFUL_UNITS[@]}"; do
    unit_stopped "$unit" || die "the rootful $unit is already running. If nothing on this machine needs it, run:
  sudo systemctl disable --now ${ROOTFUL_UNITS[*]}"
  done
  if in_docker_group; then warn "$ME is already in the docker group. This script did not do that and leaves it unchanged."; fi
  printf '   ok\n'
}

mask_rootful_docker() {
  local unit todo=()
  step "Mask the rootful Docker services, so that installing the packages cannot start them"
  for unit in "${ROOTFUL_UNITS[@]}"; do
    if unit_masked "$unit"; then skip "$unit is masked"; else todo+=("$unit"); fi
  done
  if ((${#todo[@]})); then run sudo systemctl mask "${todo[@]}"; fi
}

install_packages() {
  local package plan foreign todo=()
  step "Install packages from the Ubuntu repositories"
  for package in "${PACKAGES[@]}"; do
    if package_installed "$package"; then skip "$package is installed"; else todo+=("$package"); fi
  done
  if ((${#todo[@]} == 0)); then return; fi
  run sudo apt-get update
  # A third-party repository could offer the same package names.
  plan=$(apt-get --simulate install --no-install-recommends "${todo[@]}") || die "apt cannot install: ${todo[*]}"
  foreign=$(grep '^Inst ' <<< "$plan" | grep -vE '[ (]Ubuntu[A-Za-z]*:' || true)
  [[ -z $foreign ]] || die "these packages would not come from an Ubuntu repository:
$foreign"
  # No --yes: apt lists all packages and asks before it installs them.
  run sudo apt-get install --no-install-recommends "${todo[@]}"
}

load_module() {
  step "Load the kernel module $MODULE, which Docker's firewall rules need"
  if module_loaded; then skip "$MODULE is loaded"; else run sudo modprobe "$MODULE"; fi
  if module_persistent; then
    skip "$MODULE is loaded at boot"
  else
    run sudo sh -c "echo $MODULE >> $MODULE_FILE"
  fi
}

enable_linger() {
  step "Keep the user services of $ME running after logout"
  if linger_enabled; then skip "linger is enabled"; else run sudo loginctl enable-linger "$ME"; fi
}

install_user_service() {
  step "Install the rootless Docker user service (no root needed)"
  # Docker's setup tool checks the requirements but cannot do the installation
  # on Ubuntu: it expects the docker command next to its own scripts and stops
  # halfway. So its "check" is used, and the unit it would write is written here.
  run env PATH="$CONTRIB:$PATH" "$CONTRIB/dockerd-rootless-setuptool.sh" check
  run rootlesskit true

  if override_present; then
    skip "$OVERRIDE_FILE"
  elif [[ -e $OVERRIDE_FILE ]]; then
    die "$OVERRIDE_FILE exists with other settings. Add these lines to its [Service] section:
$NET_LINE
$PORT_LINE"
  else
    write_file "$OVERRIDE_FILE" << EOF
[Service]
# slirp4netns port driver keeps real client source addresses (needed for the ACL)
$NET_LINE
$PORT_LINE
EOF
  fi

  if unit_present; then
    skip "$UNIT_FILE"
  elif [[ -e $UNIT_FILE ]]; then
    die "$UNIT_FILE exists but does not start $CONTRIB/dockerd-rootless.sh. Move it away first."
  else
    write_file "$UNIT_FILE" << EOF
[Unit]
Description=Docker Application Container Engine (Rootless)
Documentation=https://docs.docker.com/go/rootless/
Requires=dbus.socket

[Service]
Environment=PATH=$CONTRIB:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
ExecStart=$CONTRIB/dockerd-rootless.sh
ExecReload=/bin/kill -s HUP \$MAINPID
TimeoutSec=0
RestartSec=2
Restart=always
StartLimitBurst=3
StartLimitInterval=60s
LimitNOFILE=infinity
LimitNPROC=infinity
LimitCORE=infinity
TasksMax=infinity
Delegate=yes
Type=notify
NotifyAccess=all
KillMode=mixed

[Install]
WantedBy=default.target
EOF
  fi

  if service_enabled; then skip "service is enabled"; else
    run systemctl --user daemon-reload
    run systemctl --user enable docker.service
  fi
  if service_running_with_drivers; then
    skip "service is running with the slirp4netns drivers"
  else
    run systemctl --user daemon-reload
    run systemctl --user restart docker.service
  fi
}

select_context() {
  local host
  step "Point the docker command at the rootless daemon"
  host=$(context_host)
  if [[ $host == "$SOCKET" ]]; then
    skip "context \"rootless\" exists"
  elif [[ -n $host ]]; then
    die "the Docker context \"rootless\" points to $host instead of $SOCKET"
  else
    run docker context create rootless --docker "host=$SOCKET" --description "Rootless mode"
  fi
  if context_selected; then skip "context \"rootless\" is selected"; else run docker context use rootless; fi
}

main() {
  if [[ $# -gt 1 || ($# -eq 1 && $1 != --check) ]]; then
    printf 'usage: ./setup-host.sh [--check]\n' >&2
    exit 2
  fi
  if [[ $MY_UID -eq 0 ]]; then die "run this as the normal user that will own the shop, not as root or with sudo"; fi
  if [[ -n ${DOCKER_HOST:-}${DOCKER_CONTEXT:-} ]]; then
    warn "DOCKER_HOST or DOCKER_CONTEXT is set in your shell and overrides the selected context. Remove it there; this script ignores it."
    unset DOCKER_HOST DOCKER_CONTEXT
  fi

  if [[ ${1:-} == --check ]]; then
    if check_all; then exit 0; else exit 1; fi
  fi

  preflight
  mask_rootful_docker
  install_packages
  load_module
  enable_linger
  install_user_service
  select_context
  step "Verify the result"
  if ! check_all; then die "the setup finished, but some checks failed"; fi
  printf '\nNext step: ./lampenladen up\n'
}

main "$@"
