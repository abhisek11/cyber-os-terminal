"""Unit tests for the redirect warnings in `cyber-headers` (`tool_http_headers`)."""

import contextlib
import io
import unittest
import urllib.request
from unittest import mock

import cyber_tools


def kinds(chain):
    return [kind for kind, _message in cyber_tools.redirect_warnings(chain)]


class RedirectWarningsTest(unittest.TestCase):
    def test_no_redirect_no_warnings(self):
        self.assertEqual(cyber_tools.redirect_warnings(["https://example.com/"]), [])
        self.assertEqual(cyber_tools.redirect_warnings([]), [])

    def test_same_host_https_redirect_no_warnings(self):
        chain = ["https://example.com/old", "https://example.com/new"]
        self.assertEqual(cyber_tools.redirect_warnings(chain), [])

    def test_http_to_https_upgrade_no_warnings(self):
        chain = ["http://example.com/", "https://example.com/"]
        self.assertEqual(cyber_tools.redirect_warnings(chain), [])

    def test_https_to_http_downgrade_warns(self):
        chain = ["https://example.com/login", "http://example.com/login"]
        warnings = cyber_tools.redirect_warnings(chain)
        self.assertEqual(kinds(chain), ["downgrade"])
        self.assertIn("downgraded HTTPS to HTTP", warnings[0][1])
        self.assertIn("http://example.com/login", warnings[0][1])

    def test_host_change_warns(self):
        chain = ["https://example.com/", "https://other.example.net/"]
        warnings = cyber_tools.redirect_warnings(chain)
        self.assertEqual(kinds(chain), ["host"])
        self.assertIn("example.com → other.example.net", warnings[0][1])

    def test_www_prefix_alone_is_not_a_host_change(self):
        chain = ["https://example.com", "https://www.example.com/home"]
        self.assertEqual(cyber_tools.redirect_warnings(chain), [])
        chain = ["https://www.example.com/", "https://example.com/home"]
        self.assertEqual(cyber_tools.redirect_warnings(chain), [])

    def test_downgrade_and_host_change_warn_about_both(self):
        chain = ["https://example.com/", "http://other.example.net/"]
        self.assertEqual(kinds(chain), ["downgrade", "host"])

    def test_every_hop_is_checked(self):
        chain = [
            "https://example.com/",
            "https://example.com/step-two",
            "http://example.com/step-three",
            "http://cdn.example.net/step-four",
        ]
        self.assertEqual(kinds(chain), ["downgrade", "host"])

    def test_host_comparison_ignores_case_and_trailing_dot(self):
        chain = ["https://EXAMPLE.com./", "https://example.com/"]
        self.assertEqual(cyber_tools.redirect_warnings(chain), [])

    def test_port_change_alone_is_not_a_host_change(self):
        chain = ["https://example.com:8443/", "https://example.com/"]
        self.assertEqual(cyber_tools.redirect_warnings(chain), [])


class RecordingRedirectHandlerTest(unittest.TestCase):
    def test_handler_records_each_redirect_target(self):
        handler = cyber_tools._RecordingRedirectHandler()
        req = urllib.request.Request("https://example.com/old")
        new_req = handler.redirect_request(
            req, None, 302, "Found", {}, "https://example.com/new"
        )
        self.assertIsNotNone(new_req)
        self.assertEqual(handler.redirects, ["https://example.com/new"])

    def test_handler_resolves_relative_targets(self):
        handler = cyber_tools._RecordingRedirectHandler()
        req = urllib.request.Request("https://example.com/old")
        handler.redirect_request(req, None, 302, "Found", {}, "/new")
        self.assertEqual(handler.redirects, ["https://example.com/new"])


class FakeResponse:
    def __init__(self, url):
        self.status = 200
        self.headers = {"Server": "test", "X-Frame-Options": "DENY"}
        self._url = url

    def geturl(self):
        return self._url

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class ToolHttpHeadersRedirectTest(unittest.TestCase):
    def run_tool(self, start_url, hops):
        """Run the auditor with a fake opener that walks `hops` then answers 200."""

        def fake_build_opener(handler, *args):
            opener = mock.Mock()

            def open_(req, timeout=None):
                current = req.full_url
                for hop in hops:
                    handler.redirect_request(req, None, 302, "Found", {}, hop)
                    current = hop
                return FakeResponse(current)

            opener.open.side_effect = open_
            return opener

        out = io.StringIO()
        with mock.patch.object(
            cyber_tools.urllib.request, "build_opener", side_effect=fake_build_opener
        ):
            with contextlib.redirect_stdout(out):
                cyber_tools.tool_http_headers(start_url)
        return out.getvalue()

    def test_downgrade_and_host_change_are_shown(self):
        out = self.run_tool(
            "https://example.com/login",
            ["http://other.example.net/login"],
        )
        plain = cyber_tools.ANSI_RE.sub("", out)
        self.assertIn("FINAL URL", plain)
        self.assertIn("http://other.example.net/login", plain)
        self.assertIn("1 redirect", plain)
        self.assertIn("WARNING", plain)
        self.assertIn("downgraded HTTPS to HTTP", plain)
        self.assertIn("changed host: example.com → other.example.net", plain)

    def test_same_host_redirect_shows_final_url_without_warning(self):
        out = self.run_tool(
            "https://example.com/old",
            ["https://example.com/new"],
        )
        plain = cyber_tools.ANSI_RE.sub("", out)
        self.assertIn("https://example.com/new", plain)
        self.assertNotIn("WARNING", plain)

    def test_no_redirect_shows_no_final_url_or_warning(self):
        out = self.run_tool("https://example.com/", [])
        plain = cyber_tools.ANSI_RE.sub("", out)
        self.assertNotIn("FINAL URL", plain)
        self.assertNotIn("WARNING", plain)

    def test_warning_lines_stay_inside_the_box_width(self):
        long_host = "a" * 80 + ".example.net"
        out = self.run_tool(
            "https://example.com/" + "x" * 80,
            [f"http://{long_host}/" + "y" * 80],
        )
        for line in out.splitlines():
            if "WARNING" in line or "FINAL URL" in line:
                self.assertLessEqual(
                    cyber_tools.visible_len(line), cyber_tools.BOX_INNER_WIDTH
                )


if __name__ == "__main__":
    unittest.main()
