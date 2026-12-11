import os
import sys
import tempfile
import unittest

from mh4g_build import winbuild


def script(d, name, body):
    p = os.path.join(d, name)
    open(p, "w").write(body)
    return p


class RunToolTest(unittest.TestCase):
    def test_a_script_that_raises_is_a_failure_status_not_a_crash(self):
        with tempfile.TemporaryDirectory() as d:
            lines = []
            rc = winbuild.run_tool(d, script(d, "bad.py", "raise ValueError('boom')\n"), [], lines.append, quiet=True)
            self.assertEqual(rc, 1)
            self.assertTrue(any("boom" in l for l in lines))

    def test_sys_exit_codes_and_messages_pass_through(self):
        with tempfile.TemporaryDirectory() as d:
            lines = []
            self.assertEqual(winbuild.run_tool(d, script(d, "a.py", "import sys; sys.exit(3)\n"), [], lines.append), 3)
            self.assertEqual(winbuild.run_tool(d, script(d, "b.py", "pass\n"), [], lines.append), 0)
            self.assertEqual(winbuild.run_tool(d, script(d, "c.py", "import sys; sys.exit('no good')\n"), [], lines.append), 1)
            self.assertIn("no good", lines)

    def test_the_tools_folder_and_argv_are_restored(self):
        with tempfile.TemporaryDirectory() as d:
            before = (list(sys.path), list(sys.argv))
            winbuild.run_tool(d, script(d, "a.py", "pass\n"), ["x"], lambda m: None)
            self.assertEqual((sys.path, sys.argv), before)

    def test_modules_of_the_same_name_in_two_trees_do_not_leak(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            open(os.path.join(a, "exheader.py"), "w").write("V = 'a'\n")
            open(os.path.join(b, "exheader.py"), "w").write("V = 'b'\n")
            out = []
            for d in (a, b):
                winbuild.run_tool(d, script(d, "m.py", "import exheader\nOUT.append(exheader.V)\n"), [], lambda m: None) if False else None
            # run each with a script that records the version it imported
            rec = os.path.join(a, "rec.txt")
            for d in (a, b):
                s = script(d, "m.py", f"import exheader\nopen(r'{rec}', 'a').write(exheader.V)\n")
                winbuild.run_tool(d, s, [], lambda m: None)
            self.assertEqual(open(rec).read(), "ab")
