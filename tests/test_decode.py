"""Tests for `cyber-decode`: Base64 is shown only for real Base64 text, and JWT `alg: none` is flagged."""

import base64
import contextlib
import io
import json
import unittest

import cyber_tools


def decode_output(payload):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        cyber_tools.tool_decode(payload)
    return out.getvalue()


def b64url(obj):
    return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip("=")


class DecodeBase64TextTest(unittest.TestCase):
    def test_standard_base64(self):
        self.assertEqual(cyber_tools.decode_base64_text("aGVsbG8gd29ybGQ="), "hello world")

    def test_missing_padding_is_added(self):
        self.assertEqual(cyber_tools.decode_base64_text("aGVsbG8gd29ybGQ"), "hello world")

    def test_url_safe_alphabet(self):
        text = "hi?>>~~" * 3
        encoded = base64.urlsafe_b64encode(text.encode()).decode()
        self.assertTrue("-" in encoded or "_" in encoded)
        self.assertEqual(cyber_tools.decode_base64_text(encoded), text)

    def test_plain_words_are_not_base64(self):
        for word in ("hello", "test", "abcd", "password", "deadbeef"):
            with self.subTest(word=word):
                self.assertIsNone(cyber_tools.decode_base64_text(word))

    def test_characters_outside_the_alphabet_are_rejected(self):
        for payload in ("hello world", "aGVs!bG8=", "", "===="):
            with self.subTest(payload=payload):
                self.assertIsNone(cyber_tools.decode_base64_text(payload))

    def test_padding_in_the_middle_is_rejected(self):
        self.assertIsNone(cyber_tools.decode_base64_text("aGVs=bG8="))

    def test_mixed_standard_and_url_safe_alphabets_are_rejected(self):
        self.assertIsNone(cyber_tools.decode_base64_text("ab+c-d/_"))

    def test_mostly_binary_output_is_rejected(self):
        encoded = base64.b64encode(bytes(range(0, 256, 7))).decode()
        self.assertIsNone(cyber_tools.decode_base64_text(encoded))

    def test_utf8_text_is_accepted(self):
        encoded = base64.b64encode("héllo wörld".encode()).decode()
        self.assertEqual(cyber_tools.decode_base64_text(encoded), "héllo wörld")


class ToolDecodeTest(unittest.TestCase):
    def test_plain_words_have_no_base64_line(self):
        for word in ("hello", "test", "root", "password", "deadbeef"):
            with self.subTest(word=word):
                self.assertNotIn("BASE64 DECODED", decode_output(word))

    def test_base64_line_shows_the_text(self):
        printed = decode_output("aGVsbG8gd29ybGQ=")
        self.assertIn("BASE64 DECODED", printed)
        self.assertIn("hello world", printed)

    def test_jwt_alg_none_is_flagged(self):
        token = f"{b64url({'alg': 'none', 'typ': 'JWT'})}.{b64url({'sub': '123'})}."
        printed = decode_output(token)
        self.assertIn("DETECTED JSON WEB TOKEN", printed)
        self.assertIn("alg: none", printed)

    def test_jwt_alg_none_check_ignores_case(self):
        token = f"{b64url({'alg': 'None'})}.{b64url({'sub': '123'})}.sig"
        self.assertIn("alg: none", decode_output(token))

    def test_signed_jwt_is_not_flagged(self):
        for alg in ("HS256", None):
            with self.subTest(alg=alg):
                token = f"{b64url({'alg': alg})}.{b64url({'sub': '123'})}.sig"
                self.assertNotIn("alg: none", decode_output(token))


if __name__ == "__main__":
    unittest.main()
