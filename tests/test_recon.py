"""Tests for `cyber-recon`: the ASN/geo lookup uses HTTPS and never sends a non-public address."""

import contextlib
import io
import json
import socket
import unittest
from unittest import mock

import cyber_tools

ANSWER = {
    "ip": "8.8.8.8",
    "success": True,
    "country": "United States",
    "region": "California",
    "city": "San Jose",
    "connection": {"asn": 15169, "org": "Google LLC", "isp": "Google ISP"},
}


def recon(ip, answer=None):
    """Run cyber-recon on a host that resolves to `ip`, offline. Return its output and the URLs it asked for."""
    urls = []

    def urlopen(req, timeout=None):
        urls.append(req.full_url)
        if answer is None:
            raise OSError("offline")
        return io.BytesIO(json.dumps(answer).encode())

    out = io.StringIO()
    resolved = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0))]
    with mock.patch.object(cyber_tools.socket, "getaddrinfo", return_value=resolved), \
            mock.patch.object(cyber_tools.socket, "gethostbyaddr", side_effect=OSError), \
            mock.patch.object(cyber_tools.shutil, "which", return_value=None), \
            mock.patch.object(cyber_tools.urllib.request, "urlopen", urlopen), \
            contextlib.redirect_stdout(out):
        cyber_tools.tool_recon("host.example")
    return out.getvalue(), urls


class ReconLookupTest(unittest.TestCase):
    def test_public_address_is_looked_up_over_https(self):
        out, urls = recon("8.8.8.8", ANSWER)
        self.assertEqual(urls, ["https://ipwho.is/8.8.8.8"])
        for text in ("AS15169 (Google ISP)", "Google LLC", "San Jose, California, United States"):
            self.assertIn(text, out)

    def test_non_public_addresses_are_not_sent(self):
        for ip in ("127.0.0.1", "10.0.0.1", "192.168.1.1", "172.16.0.1", "172.31.255.254",
                   "169.254.169.254", "100.64.0.1", "0.0.0.0"):
            with self.subTest(ip=ip):
                out, urls = recon(ip, ANSWER)
                self.assertEqual(urls, [])
                self.assertIn("not a public address", out)

    def test_public_neighbours_of_private_ranges_are_looked_up(self):
        for ip in ("172.15.0.1", "172.32.0.1", "100.128.0.1"):
            with self.subTest(ip=ip):
                self.assertEqual(recon(ip, ANSWER)[1], [f"https://ipwho.is/{ip}"])

    def test_missing_fields_show_a_dash(self):
        out, _ = recon("8.8.8.8", {"success": True, "city": None, "connection": None})
        self.assertIn("— (—)", out)
        self.assertNotIn("None", out.split("[2]")[1])

    def test_offline_lookup_is_skipped(self):
        self.assertIn("lookup skipped or offline", recon("8.8.8.8")[0])


if __name__ == "__main__":
    unittest.main()
