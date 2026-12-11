import io
import unittest
from contextlib import redirect_stderr, redirect_stdout

from mh4g_build import cli, messages, resources


class JobsTest(unittest.TestCase):
    def test_memory_limits_the_jobs(self):
        self.assertEqual(resources.choose_jobs(32, 8), 5)

    def test_cpus_limit_the_jobs(self):
        self.assertEqual(resources.choose_jobs(4, 16), 4)

    def test_never_less_than_one(self):
        self.assertEqual(resources.choose_jobs(8, 0.5), 1)


class MessagesTest(unittest.TestCase):
    def test_credits_name_the_authors(self):
        t = messages.credits()
        for who in ("khorne-hub", "MH4UltimateDC", "NXVK", "GPL"):
            self.assertIn(who, t)

    def test_final_notice_is_loud_and_names_the_file(self):
        t = messages.final_notice("out/sd/switch/mh4g-genesis/mh4g-genesis.nro")
        self.assertIn("NEVER", t)
        self.assertIn("mh4g-genesis.nro", t)
        self.assertIn("game", t.lower())


class CliTest(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = cli.main(argv)
        return rc, out.getvalue(), err.getvalue()

    def test_check_out_refuses_inside_the_repo_with_status_2(self):
        rc, _, err = self.run_cli(["check-out", "--out", "/w/repo/out", "--repo", "/w/repo"])
        self.assertEqual(rc, 2)
        self.assertIn("repository", err)

    def test_check_out_accepts_outside(self):
        rc, _, _ = self.run_cli(["check-out", "--out", "/w/out", "--repo", "/w/repo"])
        self.assertEqual(rc, 0)

    def test_check_version_refuses_usa(self):
        rc, _, err = self.run_cli(["check-version", "--code-sha1", "c9225f87ca3f65e8537484d029b08b8b04c3717d",
                                   "--sci-sha1", "df862f7556cd8ec22496512a358bd639a98e3cdd"])
        self.assertEqual(rc, 2)
        self.assertIn("USA v1.3.0", err)

    def test_check_version_accepts_eur(self):
        rc, out, _ = self.run_cli(["check-version", "--code-sha1", "0a927cb1a59d90c8c806fed091b3755cd518b3f8",
                                   "--sci-sha1", "4b616a9ab78781213c1bffa1840d623f7d5cfe7d"])
        self.assertEqual(rc, 0)
        self.assertIn("EUR v1.1.0", out)

    def test_unknown_command_is_status_2(self):
        rc, _, _ = self.run_cli(["nope"])
        self.assertEqual(rc, 2)
