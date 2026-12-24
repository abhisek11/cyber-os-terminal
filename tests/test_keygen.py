"""Tests for `cyber-keygen`: the entropy rating and the complex password's character classes."""

import contextlib
import io
import math
import string
import unittest
from unittest import mock

import cyber_tools


def keygen_output(length: int) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        cyber_tools.tool_keygen(length)
    return out.getvalue()


class PasswordEntropyTest(unittest.TestCase):
    def test_entropy_is_length_times_log2_of_alphabet_size(self):
        self.assertAlmostEqual(cyber_tools.password_entropy_bits(32, 88), 32 * math.log2(88))
        self.assertAlmostEqual(cyber_tools.password_entropy_bits(24, 62), 24 * math.log2(62))

    def test_keygen_reports_entropy_of_each_password_type(self):
        output = keygen_output(32)
        self.assertIn(f"{32 * math.log2(88):.1f} bits", output)  # 206.7, complex
        self.assertIn(f"{32 * math.log2(62):.1f} bits", output)  # 190.5, alphanumeric

    def test_rating_does_not_depend_on_the_sample(self):
        lines = {
            line for _ in range(5) for line in keygen_output(24).splitlines() if "ENTROPY RATING" in line
        }
        self.assertEqual(len(lines), 1, lines)


class ComplexPasswordTest(unittest.TestCase):
    CLASSES = (
        string.ascii_lowercase,
        string.ascii_uppercase,
        string.digits,
        "!@#$%^&*()-_=+[]{}|;:,.<>?",
    )

    def test_short_passwords_always_contain_every_class(self):
        for _ in range(300):
            password = cyber_tools.generate_password(8, self.CLASSES)
            self.assertEqual(len(password), 8)
            for chars in self.CLASSES:
                self.assertTrue(any(ch in chars for ch in password), (password, chars))

    def test_lengths_too_short_for_every_class_are_rejected(self):
        for length in (3, 0, -1):
            with self.subTest(length=length), self.assertRaises(ValueError):
                cyber_tools.generate_password(length, self.CLASSES)

    def test_keygen_finishes_for_very_short_lengths(self):
        for length in (3, 0, -1):
            with self.subTest(length=length):
                self.assertIn("ULTRA PASSWORD", keygen_output(length))

    def test_a_draw_missing_a_class_is_redrawn_whole(self):
        draws = iter("aaaaaaaa" + "aB3!cD4@")
        with mock.patch.object(cyber_tools.secrets, "choice", side_effect=lambda _seq: next(draws)):
            self.assertEqual(cyber_tools.generate_password(8, self.CLASSES), "aB3!cD4@")


if __name__ == "__main__":
    unittest.main()
