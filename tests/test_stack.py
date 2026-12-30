"""Network tests against real containers."""

import concurrent.futures
import os
import pathlib
import socket
import subprocess
import unittest

from stack import BASE, ROOT, Stack, start_all

IMAGE = "lampenladen-app:local"
LOOPBACK_CLIENT = "10.0.2.2"  # How rootless Docker shows loopback clients.

PROBE = """
import socket, sys
from concurrent.futures import ThreadPoolExecutor
def tcp(target):
    host, port = target.rsplit(":", 1)
    try:
        socket.create_connection((host, int(port)), 4).close()
        return "open"
    except ConnectionRefusedError:
        return "open"  # Something answered, so the target is reachable.
    except OSError:
        return "blocked"
with ThreadPoolExecutor(20) as pool:
    for target, state in zip(sys.argv[1:], pool.map(tcp, sys.argv[1:])):
        print(target, state)
"""


def private_address():
    """The VM's own private address, or None."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))  # Sends no packet.
            address = probe.getsockname()[0]
        except OSError:
            return None
    return address if address.startswith(("10.", "192.168.", "172.")) else None


def default_router():
    for line in pathlib.Path("/proc/net/route").read_text().splitlines()[1:]:
        fields = line.split()
        if fields[1] == "00000000":
            return socket.inet_ntoa(int(fields[2], 16).to_bytes(4, "little"))
    return None


VM = private_address()
STACKS = {
    "plain": Stack("plain", LISTEN_PORT="18081"),
    "waf": Stack("waf", LISTEN_PORT="18082", TRUSTED_WAF_ADDRS=LOOPBACK_CLIENT),
    "acl": Stack("acl", LISTEN_PORT="18083", LISTEN_ADDR=VM or "127.0.0.1", ACL_ENABLED="true",
                 ACL_ALLOW="192.0.2.10"),
}


def setUpModule():
    start_all(STACKS.values())


def get(name, path="/", headers=None):
    return STACKS[name].request("GET", path, headers=headers).status


class IsolationTest(unittest.TestCase):
    def targets(self):
        targets = ["10.0.2.2:22", "10.0.2.3:53", "169.254.169.254:80", "1.1.1.1:443", "example.com:443"]
        if VM:
            targets += [f"{VM}:22", f"{VM}:18083"]
        if default_router():
            targets += [f"{default_router()}:53", f"{default_router()}:80"]
        return targets

    def probe(self, command, targets):
        result = subprocess.run([*command, "python", "-c", PROBE, *targets], cwd=ROOT, text=True,
                                capture_output=True, timeout=60,
                                env={**os.environ, "COMPOSE_PROJECT_NAME": "lampenladen-test-plain"})
        self.assertEqual(result.returncode, 0, result.stderr)
        return dict(line.rsplit(" ", 1) for line in result.stdout.splitlines())

    def test_app_and_mock_reach_nothing_outside(self):
        def run(service):
            return self.probe(["docker", "compose", "exec", "-T", service], ["mock-internal:80", *self.targets()])

        services = ("app", "mock-internal")
        with concurrent.futures.ThreadPoolExecutor() as pool:
            for service, states in zip(services, pool.map(run, services)):
                with self.subTest(service):
                    self.assertEqual(states.pop("mock-internal:80"), "open")
                    self.assertEqual(set(states.values()), {"blocked"}, states)

    @unittest.skipUnless(VM, "no private address")
    def test_probe_detects_reachable_host(self):
        """Control: a container on the outer network does reach the host."""
        states = self.probe(["docker", "run", "--rm", "--network", "lampenladen-test-plain_edge", IMAGE],
                            [f"{VM}:18083"])
        self.assertEqual(states[f"{VM}:18083"], "open")

    def test_gateway_cannot_reach_mock(self):
        result = STACKS["plain"].compose("exec", "-T", "gateway", "wget", "-q", "-T", "3", "-O", "-",
                         "http://mock-internal:80/")
        self.assertNotEqual(result.returncode, 0)


class ListenTest(unittest.TestCase):
    def test_port_opens_only_on_configured_address(self):
        listening = subprocess.run(["ss", "-ltnH"], capture_output=True, text=True, check=True).stdout
        addresses = {f.split()[3] for f in listening.splitlines()}
        for stack, port in (("plain", "18081"), ("acl", "18083")):
            expected = STACKS[stack].settings["LISTEN_ADDR"]
            self.assertEqual({a for a in addresses if a.endswith(":" + port)}, {f"{expected}:{port}"})

    def test_gateway_rejects_unsafe_settings(self):
        """The gateway refuses to start even without the control script."""
        cases = [{"LISTEN_ADDR": a} for a in ("0.0.0.0", "8.8.8.8", "172.32.0.1", "10.1.2", "::")]
        cases += [{"ACL_ENABLED": "true", "ACL_ALLOW": "all; allow all"}, {"ACL_ENABLED": "maybe"}]

        def run(case):
            env = {**BASE, **case}
            flags = [f for k in ("LISTEN_ADDR", "ACL_ENABLED", "ACL_ALLOW") for f in ("-e", f"{k}={env[k]}")]
            return subprocess.run(["docker", "run", "--rm", "--network", "none", "--read-only", "--tmpfs", "/tmp",
                                   *flags, "lampenladen-gateway:local"], capture_output=True, text=True, timeout=30)

        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            for case, result in zip(cases, pool.map(run, cases)):
                with self.subTest(case):
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("ERROR", result.stderr)


class AclTest(unittest.TestCase):
    @unittest.skipUnless(VM, "no private address")
    def test_vm_itself_is_allowed(self):
        self.assertEqual(get("acl"), 200)

    def test_unlisted_address_is_denied_despite_forged_headers(self):
        """Connect from inside the gateway container: its address is not listed."""
        for header in ("X-Forwarded-For: 192.0.2.10", "X-Gateway-Peer: 192.0.2.10"):
            result = STACKS["acl"].compose("exec", "-T", "gateway", "wget", "-S", "-O", "-", "--header", header,
                             "http://127.0.0.1:8080/")
            self.assertIn("403", result.stdout)


class ClientAddressTest(unittest.TestCase):
    def log_line(self, stack, marker, headers):
        self.assertEqual(get(stack, f"/{marker}", headers), 404)
        lines = [l for l in STACKS[stack].compose("logs", "--no-log-prefix", "app").stdout.splitlines() if marker in l]
        self.assertEqual(len(lines), 1, lines)
        return lines[0]

    def client_for(self, stack, marker, headers):
        return self.log_line(stack, marker, headers).split()[0].removeprefix("client=")

    def test_log_shows_raw_peer_and_forwarded_for(self):
        forged = "203.0.113.9, 198.51.100.7 GET '/fake' 200"
        for stack, marker, headers, client, xff in (
            ("plain", "t-log-none", {}, LOOPBACK_CLIENT, "-"),
            ("plain", "t-log-ignored", {"X-Forwarded-For": "203.0.113.9"}, LOOPBACK_CLIENT, "'203.0.113.9'"),
            ("waf", "t-log-trusted", {"X-Forwarded-For": "203.0.113.9"}, "203.0.113.9", "'203.0.113.9'"),
            ("plain", "t-log-forged", {"X-Forwarded-For": forged}, LOOPBACK_CLIENT, repr(forged)),
        ):
            with self.subTest(marker):
                self.assertEqual(self.log_line(stack, marker, headers),
                                 f"client={client} peer={LOOPBACK_CLIENT} xff={xff} GET '/{marker}' 404")

    def test_forged_headers_from_untrusted_source(self):
        headers = {"X-Forwarded-For": "203.0.113.9", "X-Gateway-Peer": "203.0.113.9", "X_Gateway_Peer": "203.0.113.9"}
        self.assertEqual(self.client_for("plain", "t-forged", headers), LOOPBACK_CLIENT)

    def test_two_clients_behind_one_waf(self):
        for number, address in enumerate(("203.0.113.9", "203.0.113.10")):
            self.assertEqual(self.client_for("waf", f"t-two-{number}", {"X-Forwarded-For": address}), address)

    def test_forged_entry_through_trusted_waf(self):
        self.assertEqual(self.client_for("waf", "t-left", {"X-Forwarded-For": "1.1.1.1, 203.0.113.9"}), "203.0.113.9")


if __name__ == "__main__":
    unittest.main()
