"""Tests for `--ssl`: target parsing and the verified-then-unverified handshake in `fetch_tls_info()`."""

import contextlib
import io
import os
import socket
import ssl
import tempfile
import threading
import unittest

import cyber_tools

# Throwaway self-signed certificate for CN/SAN "localhost" (valid 2020 for 100 years) and its key. Test use only.
CERT_PEM = """-----BEGIN CERTIFICATE-----
MIIBMTCB16ADAgECAgEBMAoGCCqGSM49BAMCMBQxEjAQBgNVBAMMCWxvY2FsaG9z
dDAgFw0yMDAxMDEwMDAwMDBaGA8yMTE5MTIwODAwMDAwMFowFDESMBAGA1UEAwwJ
bG9jYWxob3N0MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEK7/Y/UIbwVPBTs0D
sEIZ5A7BgapX5B7eLRwBr1yMEFRz+qB/vtatPUR0AC/9wvLzT0nUKlGKvqm1kl2C
3/7wUaMYMBYwFAYDVR0RBA0wC4IJbG9jYWxob3N0MAoGCCqGSM49BAMCA0kAMEYC
IQDULJRYfmdL5KOO2kAaXYre0BYU/CWhfy7z5QIDYjMcqgIhAJ6NDQtvnlJh+zhg
uUqpPl5uBq762wVOjJTspR/1ptAC
-----END CERTIFICATE-----
"""
KEY_PEM = """-----BEGIN PRIVATE KEY-----
MIGHAgEAMBMGByqGSM49AgEGCCqGSM49AwEHBG0wawIBAQQgJ8YbJ53+wuSYau+N
3UEZr5nxfFy67fQk+vpEX5J7kV6hRANCAAQrv9j9QhvBU8FOzQOwQhnkDsGBqlfk
Ht4tHAGvXIwQVHP6oH++1q09RHQAL/3C8vNPSdQqUYq+qbWSXYLf/vBR
-----END PRIVATE KEY-----
"""


class ParseSslTargetTest(unittest.TestCase):
    def test_host_defaults_to_port_443(self):
        self.assertEqual(cyber_tools.parse_ssl_target("example.com"), ("example.com", 443))

    def test_host_and_port(self):
        self.assertEqual(cyber_tools.parse_ssl_target("example.com:8443"), ("example.com", 8443))

    def test_url(self):
        self.assertEqual(cyber_tools.parse_ssl_target("https://example.com:9443/x"), ("example.com", 9443))
        self.assertEqual(cyber_tools.parse_ssl_target("https://example.com/x"), ("example.com", 443))

    def test_bracketed_ipv6_with_port(self):
        self.assertEqual(cyber_tools.parse_ssl_target("[::1]:8443"), ("::1", 8443))

    def test_bracketed_ipv6_without_port(self):
        self.assertEqual(cyber_tools.parse_ssl_target("[2001:db8::1]"), ("2001:db8::1", 443))

    def test_bare_ipv6_keeps_the_whole_address(self):
        self.assertEqual(cyber_tools.parse_ssl_target("2001:db8::1"), ("2001:db8::1", 443))
        self.assertEqual(cyber_tools.parse_ssl_target("::1"), ("::1", 443))

    def test_url_with_ipv6(self):
        self.assertEqual(cyber_tools.parse_ssl_target("https://[::1]:8443/"), ("::1", 8443))

    def test_non_numeric_port_is_a_value_error(self):
        with self.assertRaises(ValueError):
            cyber_tools.parse_ssl_target("example.com:abc")


class SelfSignedServerTest(unittest.TestCase):
    """A local TLS server with a self-signed certificate, so no network is needed."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        cert_path = os.path.join(self.tmp.name, "cert.pem")
        key_path = os.path.join(self.tmp.name, "key.pem")
        with open(cert_path, "w") as fh:
            fh.write(CERT_PEM)
        with open(key_path, "w") as fh:
            fh.write(KEY_PEM)
        self.ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.ctx.load_cert_chain(cert_path, key_path)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(5)
        self.sock.settimeout(0.2)
        self.port = self.sock.getsockname()[1]
        self.stop = False
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.stop = True
        self.sock.close()
        self.thread.join(timeout=5)
        self.tmp.cleanup()

    def serve(self):
        while not self.stop:
            try:
                conn, _ = self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            try:
                with self.ctx.wrap_socket(conn, server_side=True) as tls:
                    tls.recv(1)
            except (ssl.SSLError, OSError):
                pass

    def test_untrusted_certificate_is_still_inspected_and_flagged(self):
        cert, cipher, version, verify_error = cyber_tools.fetch_tls_info("localhost", self.port)
        self.assertIn("self-signed", verify_error)
        self.assertEqual(dict(x[0] for x in cert["subject"])["commonName"], "localhost")
        self.assertTrue(version)
        self.assertTrue(cipher)

    def test_report_shows_verification_failure_and_certificate(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cyber_tools.tool_ssl_inspector(f"localhost:{self.port}")
        out = buf.getvalue()
        self.assertIn("VERIFICATION FAILED:", out)
        self.assertIn("COMMON NAME", out)
        self.assertNotIn("TLS Handshake Error", out)

    def test_connection_refused_is_still_a_handshake_error(self):
        self.stop = True
        port = self.port
        self.sock.close()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cyber_tools.tool_ssl_inspector(f"127.0.0.1:{port}")
        self.assertIn("TLS Handshake Error", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
