# Manual setup

*[Deutsche Version](manual-setup.de.md)*

You only need this page if `setup-host.sh` fails or you prefer to install by hand; otherwise follow the [README](../README.md#rootless-docker-setup).

These commands do the same as the script. Use them if you cannot run it, or to
see what it changes.

```
# Mask the rootful Docker first, so that installing it cannot start it.
sudo systemctl mask docker.service docker.socket containerd.service

sudo apt-get update
sudo apt-get install --no-install-recommends docker.io docker-compose-v2 \
     docker-buildx rootlesskit slirp4netns uidmap gitleaks

# Docker's firewall rules need this kernel module, also after a reboot.
echo nf_tables | sudo tee /etc/modules-load.d/lampenladen.conf
sudo modprobe nf_tables

# Keep the user's services running after logout.
sudo loginctl enable-linger "$(id -un)"

# Use slirp4netns as network AND port driver. The default port driver hides the
# real client address, which the ACL and the X-Forwarded-For handling need.
mkdir -p ~/.config/systemd/user/docker.service.d
cat > ~/.config/systemd/user/docker.service.d/override.conf <<'EOF'
[Service]
Environment="DOCKERD_ROOTLESS_ROOTLESSKIT_NET=slirp4netns"
Environment="DOCKERD_ROOTLESS_ROOTLESSKIT_PORT_DRIVER=slirp4netns"
EOF

# Write and start the user service. On Ubuntu this ends with the error
# "/usr/share/docker.io/contrib/docker: not found". That is expected: the tool
# looks for the docker command in the wrong place. The next block does the rest.
PATH=/usr/share/docker.io/contrib:$PATH dockerd-rootless-setuptool.sh install

# Enable the service and point the docker command at it.
systemctl --user daemon-reload
systemctl --user enable docker
systemctl --user restart docker
docker context create rootless --docker "host=unix:///run/user/$(id -u)/docker.sock"
docker context use rootless
docker info | grep -i rootless           # should print "rootless"
```
