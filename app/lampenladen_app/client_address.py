"""Finds the client address behind an optional, trusted WAF."""

import ipaddress


def parse_networks(value):
    """Parse a comma-separated list of IP addresses and networks."""
    return [
        ipaddress.ip_network(item.strip(), strict=False)
        for item in value.split(",")
        if item.strip()
    ]


def _is_trusted(address, trusted):
    return any(address in network for network in trusted)


def resolve_client(peer, forwarded_for, trusted):
    """Return the client address as a string.

    X-Forwarded-For counts only if the connection itself comes from a trusted
    WAF. It is read from right to left, because each proxy appends the address
    it saw. The first untrusted entry is the client; anything further left was
    supplied by that client and may be forged.
    """
    client = ipaddress.ip_address(peer)
    if not _is_trusted(client, trusted):
        return str(client)
    for entry in reversed(forwarded_for.split(",")):
        try:
            address = ipaddress.ip_address(entry.strip())
        except ValueError:
            break  # Malformed entry: keep the last address known to be good.
        client = address
        if not _is_trusted(address, trusted):
            break
    return str(client)
