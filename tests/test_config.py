"""Settings validation and client address logic. No containers needed."""

import importlib.machinery
import importlib.util
import pathlib
import sys
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


cli = load("lampenladen_cli", ROOT / "lampenladen")
client = load("client_address", ROOT / "app/lampenladen_app/client_address.py")


class ValidateTest(unittest.TestCase):
    def check(self, **changes):
        # The bind probe is mocked so that example addresses can be used.
        with mock.patch.object(cli.socket, "socket"):
            return cli.validate({**cli.DEFAULTS, **changes})

    def test_default_has_no_warnings(self):
        self.assertEqual(self.check(), [])

    def test_rejects_unsafe_listen_addresses(self):
        for address in ("0.0.0.0", "::", "::1", "127.0.0.2", "8.8.8.8", "172.32.0.1",
                        "169.254.1.1", "100.64.0.1", "localhost", "10.1.2.3 ", "10.1.2"):
            with self.subTest(address), self.assertRaises(cli.ConfigError):
                self.check(LISTEN_ADDR=address)

    def test_rejects_foreign_private_address(self):
        with self.assertRaises(cli.ConfigError):
            cli.validate({**cli.DEFAULTS, "LISTEN_ADDR": "172.31.255.254"})

    def test_private_address_warns_about_acl_only(self):
        for address in ("10.1.2.3", "172.16.0.1", "192.168.1.1"):
            with self.subTest(address):
                warnings = self.check(LISTEN_ADDR=address)
                self.assertEqual(len(warnings), 1)
                self.assertIn("the ACL is OFF", warnings[0])
        self.assertEqual(self.check(LISTEN_ADDR="10.1.2.3", ACL_ENABLED="true"), [])

    def test_rejects_bad_values(self):
        for bad in ({"LISTEN_PORT": "80"}, {"LISTEN_PORT": "x"}, {"ACL_ENABLED": "yes"},
                    {"ACL_ALLOW": "all;"}, {"TRUSTED_WAF_ADDRS": "waf.example"}):
            with self.subTest(bad), self.assertRaises(cli.ConfigError):
                self.check(**bad)


class ResolveClientTest(unittest.TestCase):
    def resolve(self, peer, header, trusted="192.0.2.20"):
        return client.resolve_client(peer, header, client.parse_networks(trusted))

    def test_header_ignored_from_untrusted_peer(self):
        self.assertEqual(self.resolve("198.51.100.1", "203.0.113.9"), "198.51.100.1")
        self.assertEqual(self.resolve("192.0.2.20", "203.0.113.9", trusted=""), "192.0.2.20")

    def test_trusted_waf(self):
        self.assertEqual(self.resolve("192.0.2.20", "203.0.113.9"), "203.0.113.9")

    def test_forged_left_entry_is_ignored(self):
        self.assertEqual(self.resolve("192.0.2.20", "1.1.1.1, 203.0.113.9"), "203.0.113.9")

    def test_chain_of_trusted_proxies(self):
        self.assertEqual(self.resolve("192.0.2.20", "1.1.1.1, 203.0.113.9, 192.0.2.21",
                                      trusted="192.0.2.0/24"), "203.0.113.9")

    def test_missing_or_malformed_header(self):
        for header in ("", "garbage", "203.0.113.9, garbage"):
            self.assertEqual(self.resolve("192.0.2.20", header), "192.0.2.20")


if __name__ == "__main__":
    unittest.main()
