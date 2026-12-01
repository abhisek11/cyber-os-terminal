"""install.sh keeps a user's own ~/.config/starship.toml (#44)."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
# install.sh chmods these, so a copy of the installer needs them next to it.
FILES = ["install.sh", "starship.toml", "scifi_hud.py", "cyber_tools.py",
         "cyber_search.py", "cyber_vision.py", "cyberpunk_shell.sh"]


@unittest.skipIf(os.name == "nt" or not shutil.which("bash"), "install.sh needs bash")
class InstallStarshipTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.suite = self.tmp / "suite"
        self.suite.mkdir()
        for name in FILES:
            shutil.copy(ROOT / name, self.suite / name)
        self.home = self.tmp / "home"
        self.home.mkdir()
        # A stand-in python3 so the boot preview at the end of the install does nothing.
        stub = self.tmp / "bin"
        stub.mkdir()
        (stub / "python3").write_text("#!/bin/sh\nexit 0\n")
        (stub / "python3").chmod(0o755)
        self.env = dict(os.environ, HOME=str(self.home),
                        PATH=str(stub) + os.pathsep + os.environ.get("PATH", ""))
        self.target = self.home / ".config" / "starship.toml"
        self.backup = self.home / ".config" / "starship.toml.cyber_backup"
        self.ours = (ROOT / "starship.toml").read_bytes()

    def run_install(self, *args):
        result = subprocess.run(["bash", str(self.suite / "install.sh"), *args], env=self.env,
                                capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return result.stdout.decode(errors="replace")

    def test_fresh_install_and_uninstall(self):
        self.run_install()
        self.assertEqual(self.target.read_bytes(), self.ours)
        self.assertFalse(self.backup.exists())
        self.run_install("--uninstall")
        self.assertFalse(self.target.exists())

    def test_own_config_is_backed_up_and_restored(self):
        self.target.parent.mkdir()
        self.target.write_text('format = "$all"\n')
        out = self.run_install()
        self.assertIn("Backed up your Starship config", out)
        self.assertEqual(self.backup.read_text(), 'format = "$all"\n')
        self.assertEqual(self.target.read_bytes(), self.ours)
        out = self.run_install("--uninstall")
        self.assertIn("Restored your Starship config", out)
        self.assertEqual(self.target.read_text(), 'format = "$all"\n')
        self.assertFalse(self.backup.exists())

    def test_reinstall_keeps_the_first_backup(self):
        self.target.parent.mkdir()
        self.target.write_text("mine\n")
        self.run_install()
        self.run_install()  # ours is already in place: nothing new to back up
        self.assertEqual(self.backup.read_text(), "mine\n")
        self.assertEqual(len(list(self.target.parent.glob("starship.toml.cyber_backup*"))), 1)
        self.target.write_text("edited after install\n")
        self.run_install()
        self.assertEqual(self.backup.read_text(), "mine\n")
        extra = [p for p in self.target.parent.glob("starship.toml.cyber_backup.*")]
        self.assertEqual([p.read_text() for p in extra], ["edited after install\n"])
        self.run_install("--uninstall")
        self.assertEqual(self.target.read_text(), "mine\n")


if __name__ == "__main__":
    unittest.main()
