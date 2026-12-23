"""Check that shell aliases do not force ANSI colors when piped."""

import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ShellAliasColorTest(unittest.TestCase):
    """Aliases must not emit --color=always so pipes and files stay clean."""

    def check_alias_no_force_color(self, shell, alias_name):
        if os.name == "nt":
            self.skipTest("Run POSIX profiles on a POSIX host")
        executable = shutil.which(shell)
        if not executable:
            self.skipTest(shell + " is not installed")
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp) / "cyberpunk_shell.sh"
            profile.write_text((ROOT / profile.name).read_text(encoding="utf-8"),
                               encoding="utf-8")
            # Add a fake git so `alias glog` resolves without running git.
            bindir = Path(tmp) / "bin"
            bindir.mkdir()
            fake_git = bindir / "git"
            fake_git.write_text("#!/bin/sh\necho fake-git\n", encoding="utf-8")
            fake_git.chmod(0o755)
            script = (
                'source "$1"\n'
                'alias ' + alias_name + '\n'
            )
            no_startup_files = ["--norc", "--noprofile"] if shell == "bash" else ["-f"]
            env = dict(os.environ, PATH=str(bindir) + os.pathsep + os.environ.get("PATH", ""),
                       CYBER_HUD_SHOWN="1")
            result = subprocess.run([executable, *no_startup_files, "-i", "-c", script, "shell-test",
                                     str(profile)],
                                    capture_output=True, timeout=30, env=env)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        output = result.stdout.decode(errors="replace")
        self.assertIn(alias_name, output)
        # The alias must not contain --color=always.
        self.assertNotIn("--color=always", output)

    def test_glog_no_force_color_bash(self):
        self.check_alias_no_force_color("bash", "glog")

    def test_glog_no_force_color_zsh(self):
        self.check_alias_no_force_color("zsh", "glog")


if __name__ == "__main__":
    unittest.main()
