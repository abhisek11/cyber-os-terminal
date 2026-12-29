"""Tests for local and network errors during a port scan (issue #92). No real sockets are used."""

import contextlib
import errno
import io
import re
import unittest
from unittest import mock

import cyber_tools

ANSI = re.compile(r"\x1b\[[0-9;]*m")


def scan(port_spec="1-3", workers=1):
    out = io.StringIO()
    with mock.patch.object(cyber_tools.socket, "gethostbyname", return_value="203.0.113.5"), \
            contextlib.redirect_stdout(out):
        cyber_tools.tool_port_scanner("example.test", port_spec, timeout=0.1, workers=workers)
    return ANSI.sub("", out.getvalue())


def fake_socket(connect_ex=None, raises=None):
    """A socket.socket replacement whose connect_ex returns a fixed value or whose creation fails."""
    if raises is not None:
        return mock.patch.object(cyber_tools.socket, "socket", side_effect=raises)
    sock = mock.MagicMock()
    sock.__enter__.return_value = sock
    sock.connect_ex.return_value = connect_ex
    return mock.patch.object(cyber_tools.socket, "socket", return_value=sock)


class ProbePortDetailTest(unittest.TestCase):
    def test_refused_connection_is_closed_without_error(self):
        with fake_socket(connect_ex=errno.ECONNREFUSED):
            self.assertEqual(cyber_tools.probe_port_detail("203.0.113.5", 80), (80, False, "", None))

    def test_timeout_is_closed_without_error(self):
        with fake_socket(connect_ex=errno.EAGAIN):
            self.assertEqual(cyber_tools.probe_port_detail("203.0.113.5", 80), (80, False, "", None))

    def test_local_error_is_reported(self):
        with fake_socket(raises=OSError(errno.EMFILE, "Too many open files")):
            self.assertEqual(cyber_tools.probe_port_detail("203.0.113.5", 80), (80, False, "", errno.EMFILE))

    def test_network_error_is_reported(self):
        with fake_socket(connect_ex=errno.ENETUNREACH):
            self.assertEqual(cyber_tools.probe_port_detail("203.0.113.5", 80), (80, False, "", errno.ENETUNREACH))

    def test_probe_port_keeps_its_three_item_result(self):
        with fake_socket(connect_ex=errno.ENETUNREACH):
            self.assertEqual(cyber_tools.probe_port("203.0.113.5", 80), (80, False, ""))


class PortScannerErrorsTest(unittest.TestCase):
    def test_refused_ports_print_no_warning(self):
        with fake_socket(connect_ex=errno.ECONNREFUSED):
            text = scan()
        self.assertIn("No open TCP ports detected among 3 scanned ports", text)
        self.assertNotIn("could not be probed", text)

    def test_too_many_open_files_is_counted_and_warned(self):
        with fake_socket(raises=OSError(errno.EMFILE, "Too many open files")):
            text = scan()
        self.assertIn("3 ports could not be probed", text)
        self.assertIn("Try fewer --workers.", text)
        self.assertNotIn("scanned ports", text)
        self.assertIn("among 0 tested ports", text)

    def test_unreachable_network_does_not_claim_no_open_ports(self):
        with fake_socket(connect_ex=errno.ENETUNREACH):
            text = scan()
        self.assertIn("\u2716", text)
        self.assertNotIn("No open TCP ports detected", text)

    def test_warning_fits_the_box_width(self):
        with fake_socket(raises=OSError(errno.EMFILE, "Too many open files")):
            text = scan()
        for line in text.splitlines():
            self.assertLessEqual(cyber_tools.visible_len(line), cyber_tools.BOX_INNER_WIDTH + 4, line)


if __name__ == "__main__":
    unittest.main()


def test_socket_error_text_falls_back_when_strerror_unknown(monkeypatch):
    import errno
    import cyber_tools

    monkeypatch.setattr(cyber_tools.os, "name", "posix")
    monkeypatch.setattr(cyber_tools.os, "strerror", lambda code: "Unknown error 99999")
    assert cyber_tools._socket_error_text(99999) == "error 99999"
