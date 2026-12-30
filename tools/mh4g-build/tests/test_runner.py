"""Child programs of the Windows build: no window of their own, and all of them stop when the player cancels."""
import os
import sys
import tempfile
import threading
import time
import unittest

if os.name != "nt":
    raise unittest.SkipTest("the Windows program's own code")

from mh4g_build import runner


class RunnerTest(unittest.TestCase):
    def test_status_and_output(self):
        r = runner.Runner()
        rc, out = r.run([sys.executable, "-c", "import sys; print('a'); print('b', file=sys.stderr); sys.exit(3)"])
        self.assertEqual(rc, 3)
        self.assertEqual(sorted(out.split()), ["a", "b"])

    def test_lines_arrive_as_they_are_printed(self):
        got = []
        runner.Runner().run([sys.executable, "-c", "print('uno'); print('dos')"], on_line=got.append)
        self.assertEqual(got, ["uno", "dos"])

    def test_the_child_has_no_console_window(self):
        code = "import ctypes; print(ctypes.windll.kernel32.GetConsoleWindow())"
        self.assertEqual(runner.Runner().run([sys.executable, "-c", code])[1].strip(), "0")

    def test_the_children_write_their_temporary_files_where_they_are_told(self):
        """A compiler that is stopped leaves the game's code in its temporary folder: it must be one we delete."""
        code = "import os; print(os.environ['TMP']); print(os.environ['TEMP']); print(os.environ.get('MH4G_X'))"
        with tempfile.TemporaryDirectory() as d:
            r = runner.Runner()
            r.temp = os.path.join(d, "año", "tmp")
            self.assertEqual(r.run([sys.executable, "-X", "utf8", "-c", code])[1].split("\n")[:3], [r.temp, r.temp, "None"])
            self.assertTrue(os.path.isdir(r.temp))
            env = dict(os.environ, MH4G_X="1")
            self.assertEqual(r.run([sys.executable, "-X", "utf8", "-c", code], env=env)[1].split("\n")[:3], [r.temp, r.temp, "1"])
            self.assertNotEqual(env["TMP"], r.temp)

    def test_stop_ends_the_running_ones_with_their_children_and_refuses_new_ones(self):
        r = runner.Runner()
        inner = "import time; time.sleep(60)"
        outer = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {inner!r}])"
        err = []

        def go():
            try:
                r.run([sys.executable, "-c", outer])
            except runner.Cancelled:
                err.append("cancelled")
        t = threading.Thread(target=go)
        t.start()
        time.sleep(1.0)
        t0 = time.time()
        r.stop()
        t.join(10)
        self.assertFalse(t.is_alive())
        self.assertLess(time.time() - t0, 8)
        self.assertEqual(err, ["cancelled"])
        with self.assertRaises(runner.Cancelled):
            r.run([sys.executable, "-c", "pass"])

    def test_cancelled_is_not_swallowed_by_except_exception(self):
        self.assertFalse(issubclass(runner.Cancelled, Exception))


if __name__ == "__main__":
    unittest.main()
