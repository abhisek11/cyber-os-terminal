"""The ls and cat aliases must give plain text in pipes and colors only on a terminal (#28)."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Stand-in for eza and batcat: prints its own name and arguments instead of any file.
FAKE_TOOL = '#!/bin/sh\necho "${0##*/} $*"\n'


@unittest.skipIf(os.name == "nt", "Run POSIX profiles on a POSIX host")
class ShellAliasesTest(unittest.TestCase):
    def run_shell(self, shell, command, on_terminal=False, **extra_env):
        """Load the profile, run command with fake eza/batcat on PATH and return its stdout."""
        executable = shutil.which(shell)
        if not executable:
            self.skipTest(shell + " is not installed")
        with tempfile.TemporaryDirectory() as tmp:
            tools = Path(tmp) / "bin"
            tools.mkdir()
            for name in ("eza", "batcat"):
                (tools / name).write_text(FAKE_TOOL, encoding="utf-8")
                (tools / name).chmod(0o755)
            profile = Path(tmp) / "cyberpunk_shell.sh"
            profile.write_text((ROOT / profile.name).read_text(encoding="utf-8"), encoding="utf-8")
            (Path(tmp) / "note.txt").write_text("plain note\n", encoding="utf-8")
            no_startup_files = ["--norc", "--noprofile"] if shell == "bash" else ["-f"]
            env = dict(os.environ, HOME=tmp, PATH=str(tools) + os.pathsep + os.environ["PATH"],
                       CYBER_HUD_SHOWN="1")
            env.pop("CYBER_OS_NO_ALIASES", None)
            env.update(extra_env)
            # eval parses the command after the profile has defined its aliases.
            argv = [executable, *no_startup_files, "-i", "-c", 'source "$1"\neval "$2"',
                    "shell-test", str(profile), command]
            options = dict(cwd=tmp, env=env, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE,
                           timeout=30)
            if not on_terminal:
                result = subprocess.run(argv, stdout=subprocess.PIPE, **options)
                output = result.stdout
            else:
                import pty
                reader, writer = pty.openpty()
                try:
                    result = subprocess.run(argv, stdout=writer, **options)
                    output = os.read(reader, 65536)
                finally:
                    os.close(writer)
                    os.close(reader)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return output.decode().replace("\r\n", "\n")

    def test_cat_is_the_real_cat_in_a_pipe(self):
        for shell in ("bash", "zsh"):
            with self.subTest(shell=shell):
                self.assertEqual(self.run_shell(shell, "cat note.txt | command cat"), "plain note\n")
                self.assertEqual(self.run_shell(shell, "cat < note.txt"), "plain note\n")

    def test_cat_uses_bat_on_a_terminal(self):
        for shell in ("bash", "zsh"):
            with self.subTest(shell=shell):
                output = self.run_shell(shell, "cat note.txt", on_terminal=True)
                self.assertIn("batcat --style=numbers,changes", output)
                self.assertIn("note.txt", output)

    def test_cat_with_a_flag_is_the_real_cat_on_a_terminal(self):
        for shell in ("bash", "zsh"):
            with self.subTest(shell=shell):
                output = self.run_shell(shell, "cat -u note.txt", on_terminal=True)
                self.assertIn("plain note", output)
                self.assertNotIn("batcat", output)

    def test_ls_leaves_the_color_choice_to_eza(self):
        for shell in ("bash", "zsh"):
            with self.subTest(shell=shell):
                output = self.run_shell(shell, "ls")
                self.assertIn("eza ", output)
                self.assertIn("--color=auto", output)
                self.assertNotIn("--color=always", output)

    def test_no_aliases_switch_keeps_the_plain_commands(self):
        for shell in ("bash", "zsh"):
            with self.subTest(shell=shell):
                output = self.run_shell(shell, "alias; type cyber-ports", CYBER_OS_NO_ALIASES="1")
                for name in ("ls", "ll", "cat", "bat", "top", "grep", "df", "gs"):
                    self.assertNotRegex(output, r"(?m)^(alias )?%s=" % name)
                self.assertRegex(output, r"(?m)^(alias )?hud=")
                self.assertIn("cyber-ports is a", output)


if __name__ == "__main__":
    unittest.main()
