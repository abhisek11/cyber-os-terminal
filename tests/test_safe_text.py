"""Tests for safe_text() and control-character sanitization in command output."""

import contextlib
import io
import unittest
from unittest.mock import patch

import cyber_search
import cyber_tools


class SafeTextTest(unittest.TestCase):
    def test_replaces_c0_del_and_c1_control_characters(self):
        for mod in (cyber_search, cyber_tools):
            with self.subTest(module=mod.__name__):
                cleaned = mod.safe_text("a\x1b[2Jb\x07\t\n\r\x7f\x80\x9bc")
                self.assertNotIn("\x1b", cleaned)
                self.assertNotIn("\x07", cleaned)
                self.assertNotIn("\t", cleaned)
                self.assertNotIn("\n", cleaned)
                self.assertNotIn("\r", cleaned)
                self.assertNotIn("\x7f", cleaned)
                self.assertNotIn("\x9b", cleaned)
                self.assertIn("\ufffd", cleaned)

    def test_preserves_ordinary_and_non_ascii_text(self):
        for mod in (cyber_search, cyber_tools):
            with self.subTest(module=mod.__name__):
                self.assertEqual(mod.safe_text("café 日本語 hello-123"), "café 日本語 hello-123")


class SanitizedOutputTest(unittest.TestCase):
    def test_render_browser_history_strips_escape_sequences(self):
        fake_rows = [
            {
                "browser": "Chrome",
                "time": "2027-01-01 05:00",
                "visits": 3,
                "title": "Evil\x1b[2J\x1b]0;pwned\x07Title",
                "url": "https://example.com/\x1b[31mred",
            }
        ]
        buf = io.StringIO()
        with (
            patch("cyber_search._discover_browser_dbs", return_value=[]),
            patch("cyber_search.search_browser_history", return_value=fake_rows),
            contextlib.redirect_stdout(buf),
        ):
            cyber_search.render_browser_history("Evil")

        out = buf.getvalue()
        stripped = cyber_search.ANSI_RE.sub("", out)
        self.assertNotIn("\x1b", stripped)
        self.assertNotIn("\x07", stripped)
        self.assertIn("Evil", stripped)
        self.assertIn("Title", stripped)

    def test_tool_jobs_and_threads_strips_escape_sequences_from_crontab(self):
        fake_cron = "* * * * * echo \x1b[2J\x1b]0;pwned\x07hi\n"
        buf = io.StringIO()
        with (
            patch("cyber_tools.OS_NAME", "Linux"),
            patch("cyber_tools.subprocess.check_output", return_value=fake_cron),
            patch("cyber_tools.os.path.isdir", return_value=False),
            patch("cyber_tools.shutil.which", return_value=None),
            contextlib.redirect_stdout(buf),
        ):
            cyber_tools.tool_jobs_and_threads()

        out = buf.getvalue()
        stripped = cyber_tools.ANSI_RE.sub("", out)
        self.assertNotIn("\x1b", stripped)
        self.assertNotIn("\x07", stripped)
        self.assertIn("echo", stripped)


if __name__ == "__main__":
    unittest.main()
