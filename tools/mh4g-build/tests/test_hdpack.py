import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from mh4g_build import cli, hdpack
from mh4g_build.errors import Refusal


def touch(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"x")


class NameTest(unittest.TestCase):
    def test_default_name_comes_from_the_folder_and_is_made_safe(self):
        self.assertEqual(hdpack.safe_name(None, "My HD Pack (v2)"), "My-HD-Pack-v2")

    def test_given_name_is_kept_when_safe(self):
        self.assertEqual(hdpack.safe_name("mh4u-hd", "ignored"), "mh4u-hd")

    def test_hdpk_extension_is_not_doubled(self):
        self.assertEqual(hdpack.safe_name("pack.hdpk", "x"), "pack")

    def test_path_separators_are_refused(self):
        for bad in ("a/b", "a\\b", "..", "../x"):
            with self.assertRaises(Refusal):
                hdpack.safe_name(bad, "x")

    def test_an_empty_name_is_refused(self):
        with self.assertRaises(Refusal):
            hdpack.safe_name("", "!!!")


class ExcludeTest(unittest.TestCase):
    def test_plain_folder_names_pass(self):
        self.assertEqual(hdpack.check_excludes(["Xbox buttons upscaled", "UI"]), ["Xbox buttons upscaled", "UI"])

    def test_paths_and_empty_names_are_refused(self):
        for bad in ("a/b", "a\\b", "", "  "):
            with self.assertRaises(Refusal):
                hdpack.check_excludes([bad])


class ScanTest(unittest.TestCase):
    def test_counts_images_by_kind(self):
        with tempfile.TemporaryDirectory() as d:
            touch(os.path.join(d, "id", "UI", "tex1_16x16_AAAA_13.png"))
            touch(os.path.join(d, "id", "tex1_16x16_BBBB_13.PNG"))
            touch(os.path.join(d, "id", "tex1_16x16_CCCC_13.dds"))
            touch(os.path.join(d, "id", "tex1_16x16_DDDD_13.ktx2"))
            touch(os.path.join(d, "id", "notes.txt"))
            c = hdpack.scan_pack(d)
            self.assertEqual((c.png, c.dds, c.ktx2), (2, 1, 1))

    def test_a_missing_folder_is_refused(self):
        with self.assertRaises(Refusal):
            hdpack.scan_pack(os.path.join(tempfile.gettempdir(), "no-such-pack-mh4g"))

    def test_a_folder_without_images_is_refused_with_the_layout_hint(self):
        with tempfile.TemporaryDirectory() as d:
            touch(os.path.join(d, "readme.txt"))
            with self.assertRaises(Refusal) as c:
                hdpack.scan_pack(d)
            self.assertIn("tex1_", c.exception.en)

    def test_a_file_instead_of_a_folder_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.zip")
            touch(p)
            with self.assertRaises(Refusal) as c:
                hdpack.scan_pack(p)
            self.assertIn("folder", c.exception.en)


class ToolArgsTest(unittest.TestCase):
    def test_defaults_are_the_ones_of_the_directors_archive(self):
        self.assertEqual(hdpack.tool_args([]), ["--scale", "half", "--max-size", "2048", "--verify"])

    def test_each_exclusion_is_its_own_option(self):
        self.assertEqual(hdpack.tool_args(["A b", "C"])[-4:], ["--exclude-dir", "A b", "--exclude-dir", "C"])


class CliTest(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = cli.main(argv)
        return rc, out.getvalue(), err.getvalue()

    def test_hdpack_check_prints_the_name_and_the_tool_arguments(self):
        with tempfile.TemporaryDirectory() as d:
            touch(os.path.join(d, "a", "tex1_16x16_AAAA_13.png"))
            rc, out, _ = self.run_cli(["hdpack-check", "--pack", d, "--name", "mine", "--exclude-dir", "UI x"])
            self.assertEqual(rc, 0)
            lines = out.splitlines()
            self.assertEqual(lines[0], "name=mine")
            self.assertEqual(lines[1:], ["--scale", "half", "--max-size", "2048", "--verify", "--exclude-dir", "UI x"])

    def test_hdpack_check_refuses_an_empty_pack_with_status_2(self):
        with tempfile.TemporaryDirectory() as d:
            rc, _, err = self.run_cli(["hdpack-check", "--pack", d])
            self.assertEqual(rc, 2)
            self.assertIn("error", err)
