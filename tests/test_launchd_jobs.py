"""`cyber-jobs` and the HUD count macOS launchd jobs from their .plist files."""

import contextlib
import io
import os
import plistlib
import tempfile
import unittest
from unittest import mock

import cyber_tools
import scifi_hud


class LaunchdJobsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name

    def write(self, name, job):
        data = job if isinstance(job, bytes) else plistlib.dumps(job)
        with open(os.path.join(self.dir, name), "wb") as f:
            f.write(data)

    def jobs(self):
        return cyber_tools.list_launchd_jobs((self.dir, os.path.join(self.dir, "missing")))

    def test_label_and_command_are_read(self):
        self.write("b.plist", {"Label": "com.example.sync", "ProgramArguments": ["/usr/bin/rsync", "-a", "x"]})
        self.write("a.plist", plistlib.dumps({"Label": "com.example.one", "Program": "/bin/one"}, fmt=plistlib.FMT_BINARY))
        self.assertEqual(
            self.jobs(), [("com.example.one", "/bin/one"), ("com.example.sync", "/usr/bin/rsync -a x")]
        )

    def test_program_arguments_as_one_string_is_not_split_into_letters(self):
        self.write("a.plist", {"Label": "a", "ProgramArguments": "/bin/one"})
        self.assertEqual(self.jobs(), [("a", "/bin/one")])

    def test_a_multi_line_script_stays_on_one_line(self):
        self.write("a.plist", {"Label": "a", "ProgramArguments": ["/bin/sh", "-c", "echo 1\n  echo 2"]})
        self.assertEqual(self.jobs(), [("a", "/bin/sh -c echo 1 echo 2")])

    def test_a_broken_or_incomplete_plist_is_still_listed(self):
        self.write("broken.plist", b"not a plist")
        self.write("empty.plist", {})
        self.write("list.plist", [1, 2])
        self.assertEqual(
            self.jobs(),
            [("broken", "unreadable plist"), ("empty", "no command"), ("list", "unreadable plist")],
        )

    def test_other_files_are_ignored(self):
        self.write("notes.txt", b"")
        self.write("._a.plist", b"")
        self.assertEqual(self.jobs(), [])

    def run_on_a_mac(self, module, function):
        """Run `function` as on macOS, with only this test's folder for launchd jobs and no cron jobs."""
        real_listdir = os.listdir

        def listdir(path):
            if path in (self.dir, os.path.expanduser("~/Library/LaunchAgents")):
                return real_listdir(self.dir)
            raise FileNotFoundError(path)

        out = io.StringIO()
        with mock.patch.object(module, "OS_NAME", "Darwin"), mock.patch.object(
            cyber_tools, "LAUNCHD_DIRS", (self.dir,)
        ), mock.patch.object(
            module.subprocess, "check_output", side_effect=OSError
        ), mock.patch.object(module.os, "listdir", listdir), contextlib.redirect_stdout(out):
            result = function()
        return result, cyber_tools.ANSI_RE.sub("", out.getvalue())

    def test_cyber_jobs_and_the_hud_show_the_same_count(self):
        self.write("one.plist", {"Label": "one", "Program": "/bin/one"})
        self.write("two.plist", {"Label": "two", "Program": "/bin/two"})
        _, text = self.run_on_a_mac(cyber_tools, cyber_tools.tool_jobs_and_threads)
        self.assertRegex(text, r"launchd Agents/Daemons : 2\n")
        self.assertIn("2 active scheduled/daemon jobs", text)
        self.assertIn("• one /bin/one\n", text)
        (_, _, scheduled), _ = self.run_on_a_mac(scifi_hud, scifi_hud.get_threads_and_jobs_summary)
        self.assertEqual(scheduled, 2)

    def test_a_long_label_stays_inside_the_box(self):
        self.write("a.plist", {"Label": "L" * 120, "Program": "/bin/one"})
        _, text = self.run_on_a_mac(cyber_tools, cyber_tools.tool_jobs_and_threads)
        (line,) = [ln for ln in text.splitlines() if "• LLL" in ln]
        self.assertLessEqual(cyber_tools.visible_len(line), 88)
        self.assertTrue(line.endswith("…"))

    def test_a_long_list_is_cut_but_the_count_is_full(self):
        for i in range(18):
            self.write(f"{i:02}.plist", {"Label": f"job{i:02}", "Program": "/bin/x"})
        _, text = self.run_on_a_mac(cyber_tools, cyber_tools.tool_jobs_and_threads)
        self.assertRegex(text, r"launchd Agents/Daemons : 18\n")
        self.assertIn("• job14 /bin/x\n    … and 3 more\n", text)
        self.assertNotIn("job15", text)


if __name__ == "__main__":
    unittest.main()
