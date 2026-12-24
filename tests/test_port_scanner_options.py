"""Unit tests for the `--workers` and `--timeout` options of `--ports`."""

import contextlib
import io
import sys
import unittest
from unittest import mock

import cyber_tools


class PortScannerOptionsTest(unittest.TestCase):
    def _run(self, *argv):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["cyber_tools.py", *argv]), \
                mock.patch.object(cyber_tools, "tool_port_scanner") as scanner, \
                contextlib.redirect_stdout(out):
            cyber_tools.main()
        return scanner

    def test_defaults_keep_previous_behaviour(self):
        scanner = self._run("--ports", "127.0.0.1")
        scanner.assert_called_once_with("127.0.0.1", "common", timeout=0.4, workers=64)

    def test_workers_and_timeout_are_forwarded(self):
        scanner = self._run("--ports", "127.0.0.1", "--workers", "8", "--timeout", "1.5")
        scanner.assert_called_once_with("127.0.0.1", "common", timeout=1.5, workers=8)

    def test_invalid_values_are_rejected(self):
        for flag, value in (("--workers", "0"), ("--workers", "x"), ("--timeout", "0"), ("--timeout", "-1"),
                            ("--workers", "100000"), ("--timeout", "inf"), ("--timeout", "1e300")):
            with self.subTest(flag=flag, value=value):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    self._run("--ports", "127.0.0.1", flag, value)

    def test_scanner_uses_requested_worker_count(self):
        with mock.patch.object(cyber_tools.concurrent.futures, "ThreadPoolExecutor") as pool, \
                mock.patch.object(cyber_tools.socket, "gethostbyname", return_value="127.0.0.1"), \
                contextlib.redirect_stdout(io.StringIO()):
            pool.return_value.__enter__.return_value.submit.side_effect = RuntimeError("stop")
            with self.assertRaises(RuntimeError):
                cyber_tools.tool_port_scanner("127.0.0.1", "80", timeout=0.1, workers=5)
        pool.assert_called_once_with(max_workers=5)


if __name__ == "__main__":
    unittest.main()
