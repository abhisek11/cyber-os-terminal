"""`--headers` verifies TLS by default and says when it grades an error page (issue #6)."""

import contextlib
import io
import ssl
import unittest
import urllib.error
from unittest import mock

import cyber_tools


class FakeResponse:
    def __init__(self, status=200, url="https://example.com", headers=None):
        self.status = status
        self._url = url
        self.headers = headers or {}

    def geturl(self):
        return self._url

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def run(url, insecure=False, response=None, error=None):
    """Runs tool_http_headers with urlopen faked; returns (output, the SSL context it was given)."""
    seen = {}

    def fake_urlopen(req, timeout, context):
        seen["context"] = context
        if error is not None:
            raise error
        return response or FakeResponse(url=url)

    out = io.StringIO()
    with mock.patch.object(cyber_tools.urllib.request, "urlopen", fake_urlopen), contextlib.redirect_stdout(out):
        cyber_tools.tool_http_headers(url, insecure=insecure)
    return out.getvalue(), seen.get("context")


class TlsVerificationTests(unittest.TestCase):
    def test_certificates_are_verified_by_default(self):
        _, ctx = run("https://example.com")
        self.assertEqual(ctx.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(ctx.check_hostname)

    def test_insecure_disables_verification_and_says_so(self):
        out, ctx = run("https://example.com", insecure=True)
        self.assertEqual(ctx.verify_mode, ssl.CERT_NONE)
        self.assertFalse(ctx.check_hostname)
        self.assertIn("--insecure", out)
        self.assertIn("verification is OFF", out)

    def test_a_bad_certificate_is_reported_and_not_graded(self):
        bad = ssl.SSLCertVerificationError(1, "certificate has expired")
        out, _ = run("https://expired.badssl.com", error=urllib.error.URLError(bad))
        self.assertIn("TLS certificate verification failed", out)
        self.assertIn("certificate has expired", out)
        self.assertIn("--insecure", out)
        self.assertNotIn("SECURITY POSTURE SCORE", out)

    def test_other_failures_keep_the_generic_message(self):
        out, _ = run("https://example.com", error=urllib.error.URLError(OSError("connection refused")))
        self.assertIn("HTTP Request failed", out)
        self.assertNotIn("TLS certificate verification failed", out)


class GradedResponseTests(unittest.TestCase):
    def test_error_responses_are_flagged(self):
        err = urllib.error.HTTPError("https://example.com/x", 403, "Forbidden", {}, None)
        out, _ = run("https://example.com/x", error=err)
        self.assertIn("HTTP 403 is an error response", out)
        self.assertIn("SECURITY POSTURE SCORE", out)

    def test_success_is_not_flagged(self):
        out, _ = run("https://example.com")
        self.assertNotIn("is an error response", out)

    def test_the_final_url_after_redirects_is_shown(self):
        out, _ = run("https://example.com", response=FakeResponse(url="https://www.example.com/home"))
        self.assertIn("https://www.example.com/home", out)
        self.assertIn("redirects were followed", out)

    def test_no_redirect_line_when_the_url_did_not_change(self):
        out, _ = run("https://example.com")
        self.assertNotIn("redirects were followed", out)


class CliTests(unittest.TestCase):
    def test_insecure_flag_is_passed_through(self):
        with mock.patch.object(cyber_tools, "tool_http_headers") as tool, \
                mock.patch("sys.argv", ["cyber_tools.py", "--headers", "https://example.com", "--insecure"]):
            cyber_tools.main()
        tool.assert_called_once_with("https://example.com", insecure=True)

    def test_verification_stays_on_without_the_flag(self):
        with mock.patch.object(cyber_tools, "tool_http_headers") as tool, \
                mock.patch("sys.argv", ["cyber_tools.py", "--headers", "https://example.com"]):
            cyber_tools.main()
        tool.assert_called_once_with("https://example.com", insecure=False)


if __name__ == "__main__":
    unittest.main()
