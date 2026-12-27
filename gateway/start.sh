#!/bin/sh
# Validates the network settings again, in case Compose was started directly,
# then writes the nginx configuration with the optional ACL.
set -eu
fail() { echo "gateway: ERROR: $*" >&2; exit 1; }

is_ipv4() {
  echo "$1" | awk -F. 'NF!=4 {exit 1} {for (i=1;i<=4;i++) if ($i !~ /^(0|[1-9][0-9]?[0-9]?)$/ || $i>255) exit 1}'
}
is_private() {
  case "$1" in
    10.*|192.168.*) return 0 ;;
    172.*) second=${1#172.}; second=${second%%.*}; [ "$second" -ge 16 ] && [ "$second" -le 31 ] ;;
    *) return 1 ;;
  esac
}

is_ipv4 "$LISTEN_ADDR" || fail "LISTEN_ADDR is not an IPv4 address"
if [ "$LISTEN_ADDR" = 127.0.0.1 ]; then
  # Rootless Docker shows loopback clients under this internal address.
  self=10.0.2.2
elif is_private "$LISTEN_ADDR"; then
  self=$LISTEN_ADDR
else
  fail "LISTEN_ADDR must be 127.0.0.1 or a private (RFC1918) address"
fi

rules=""
case "$ACL_ENABLED" in
  true)
    rules="allow $self;"
    for entry in $(echo "$ACL_ALLOW" | tr ',' ' '); do
      address=${entry%%/*}
      is_ipv4 "$address" || fail "ACL_ALLOW: invalid entry"
      if [ "$entry" != "$address" ]; then
        prefix=${entry#*/}
        echo "$prefix" | grep -Eq '^([0-9]|[12][0-9]|3[0-2])$' || fail "ACL_ALLOW: invalid prefix length"
      fi
      rules="$rules allow $entry;"
    done
    rules="$rules deny all;"
    ;;
  false)
    [ "$LISTEN_ADDR" = 127.0.0.1 ] || echo "gateway: WARNING: reachable from the network and the ACL is OFF" >&2
    ;;
  *) fail "ACL_ENABLED must be true or false" ;;
esac

sed "s|#ACL#|$rules|" /etc/lampenladen/nginx.conf.template > /tmp/nginx.conf
exec nginx -c /tmp/nginx.conf -g 'daemon off;'
