import os
import unittest

from mh4g_build import layout
from mh4g_build.errors import Refusal


class InsideTest(unittest.TestCase):
    def test_inside_and_equal(self):
        self.assertTrue(layout.is_inside("/home/a/repo/out", "/home/a/repo"))
        self.assertTrue(layout.is_inside("/home/a/repo", "/home/a/repo"))

    def test_siblings_with_a_common_prefix_are_not_inside(self):
        self.assertFalse(layout.is_inside("/home/a/repo2/out", "/home/a/repo"))

    def test_parent_is_not_inside_child(self):
        self.assertFalse(layout.is_inside("/home/a", "/home/a/repo"))

    def test_windows_paths_ignore_case_and_slash_direction(self):
        self.assertTrue(layout.is_inside("C:\\Data\\A\\Repo\\out\\sd", "c:/data/a/repo"))
        self.assertFalse(layout.is_inside("D:\\out", "C:\\out"))

    def test_dot_dot_is_resolved(self):
        self.assertTrue(layout.is_inside("/r/x/../repo/out", "/r/repo"))
        self.assertFalse(layout.is_inside("/r/repo/../out", "/r/repo"))


class CheckOutTest(unittest.TestCase):
    def test_inside_the_checkout_is_refused(self):
        with self.assertRaises(Refusal) as c:
            layout.check_out("/w/repo/out", "/w/repo")
        self.assertIn("repository", c.exception.en)

    def test_outside_is_fine(self):
        layout.check_out("/w/out", "/w/repo")


class PathsTest(unittest.TestCase):
    def test_the_sd_mirror(self):
        p = layout.paths("/o")
        self.assertEqual(p["nro"], "/o/sd/switch/mh4g-genesis/mh4g-genesis.nro")
        self.assertEqual(p["game"], "/o/sd/switch/mh4g/native/game")
        self.assertEqual(p["user_play"], "/o/sd/switch/mh4g/native/user-play")
        self.assertEqual(p["manifest"], "/o/MANIFEST.txt")


class ManifestTest(unittest.TestCase):
    def test_lines_are_sorted_and_hold_only_hash_size_and_name(self):
        text = layout.manifest_text([("b/x", 5, "ab" * 32), ("a/y", 7, "cd" * 32)])
        lines = text.strip().splitlines()
        self.assertEqual(lines[0], "cd" * 32 + "  7  a/y")
        self.assertEqual(lines[1], "ab" * 32 + "  5  b/x")
        self.assertTrue(text.endswith("\n"))
        self.assertNotIn("\r", text)
