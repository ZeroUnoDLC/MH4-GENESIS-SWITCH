"""The notices the Windows program ships must name every third-party part its binaries carry (PLAN 18)."""
import os
import re
import subprocess
import sys
import tempfile
import unittest

NOTICES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "exe", "notices")
sys.path.insert(0, os.path.dirname(NOTICES))
# component -> a phrase of its own licence text that must be there, whole
PARTS = {
    "Mesa / NXVK": "Permission is hereby granted, free of charge",
    "libnx": "Copyright 2017-2018 libnx Authors",
    "switch-tools": "Permission to use, copy, modify, and/or distribute this software",
    "newlib": "Copyright (c) 1994-2009  Red Hat, Inc.",
    "GCC Runtime Library Exception": "GCC RUNTIME LIBRARY EXCEPTION",
    "Montserrat (shared font)": "SIL OPEN FONT LICENSE Version 1.1",
    "Unifont (shared font)": "GNU Font Embedding Exception",
    "Rust standard library": "The Rust Project",
    "hashbrown": "Amanieu d'Antras",
    "expat": "Expat maintainers",
    "zlib": "Jean-loup Gailly",
    "xxHash": "Yann Collet",
    "BLAKE3": "CC0",
    "plume": "renderbag",
    "Vulkan Memory Allocator": "Advanced Micro Devices",
    "volk": "Arseny Kapoulkine",
    "fmt": "Victor Zverovich",
    "ENet": "Lee Salzman",
    "LodePNG": "Lode Vandevenne",
    "basis_universal": "Apache License",
    "bc7enc": "Richard Geldreich",
    "glslang": "Khronos",
    "inih": "Ben Hoyt",
    "Python": "PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2",
    "PyInstaller": "Bootloader Exception",
    "Pillow": "Fredrik Lundh",
    "AMD FSR 1": "Advanced Micro Devices",
    "font8x8": "Public Domain",
    "LLVM runtime libraries": "LLVM Exceptions to the Apache 2.0 License",
    "mingw-w64 runtime": "by the mingw-w64 project",
    "winpthreads": "Copyright (c) 2011 mingw-w64 project",
    "Inno Setup": "Jordan Russell",
}


# what the official Windows Python and Pillow's Windows package carry inside: named in their own section
INSIDE = {
    "Python": ("Additional Conditions for this Windows binary build", "bzip2/libbzip2", "libffi", "OpenSSL", "expat", "libmpdec",
               "Regents of the University of\nCalifornia, Sun Microsystems"),
    "Pillow": ("libjpeg-turbo", "LibTIFF", "libwebp", "libavif", "openjpeg", "freetype", "lcms2", "zlib-ng"),
}


def read(name):
    with open(os.path.join(NOTICES, name), encoding="utf-8") as f:
        return f.read()


class Notices(unittest.TestCase):
    def test_every_part_has_its_section_and_its_text(self):
        text = read("THIRD_PARTY_LICENSES.txt")
        sections = dict(re.findall(r"^#{5} (.+?) #{5}\n(.*?)(?=^#{5} |\Z)", text, re.M | re.S))
        for part, phrase in PARTS.items():
            with self.subTest(part=part):
                self.assertIn(part, sections)
                self.assertIn(phrase.lower(), sections[part].lower())

    def test_python_and_pillow_name_what_they_carry_inside(self):
        text = read("THIRD_PARTY_LICENSES.txt")
        sections = dict(re.findall(r"^#{5} (.+?) #{5}\n(.*?)(?=^#{5} |\Z)", text, re.M | re.S))
        for part, phrases in INSIDE.items():
            for phrase in phrases:
                with self.subTest(part=part, phrase=phrase):
                    self.assertIn(phrase, sections[part])

    def test_the_sources_have_no_open_question(self):
        text = read("SOURCES.txt")
        self.assertNotIn("to be confirmed", text)
        for tag in ("devkitA64_r30", "v4.12.0", "v1.13.1", "a5841f80f80567a15a27653ded53a50d565d28c9", "make_hdpack_exe.sh", "is-7_1_1"):
            self.assertIn(tag, text)

    def test_the_converter_is_built_from_what_the_sources_say(self):
        script = open(os.path.join(os.path.dirname(NOTICES), "make_hdpack_exe.sh"), encoding="utf-8").read()
        image = re.search(r"^IMAGE=(\S+)", script, re.M)[1]
        self.assertIn(image, read("SOURCES.txt"))
        for part in ("hdpack_win_compat.h", "hdpack_win.manifest"):
            self.assertIn(part, script)
            self.assertTrue(os.path.isfile(os.path.join(os.path.dirname(NOTICES), part)))

    def test_the_logo_is_told_apart_from_the_gpl(self):
        self.assertIn("is not under the GPL", read("NOTICE.txt"))

    def test_nothing_personal(self):
        for name in os.listdir(NOTICES):
            self.assertIsNone(re.search(r"[A-Za-z]:[\\/]Users", read(name)), name)


@unittest.skipUnless(os.name == "nt", "the Windows program is packaged on Windows")
class WhatPillowBrings(unittest.TestCase):
    """Pillow's font library carries Raqm, whose licence is not in Pillow's own file; the program draws no text with Pillow."""

    def test_the_pictures_need_no_font_library(self):
        import build_exe
        self.assertIn("PIL._imagingft", build_exe.LEFT_OUT)
        code = (f"import sys; sys.modules.update(dict.fromkeys({build_exe.LEFT_OUT!r})); sys.path.insert(0, {build_exe.CORE!r}); "
                "from mh4g_build import theme; print(theme.badge(32).size)")
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "(32, 32)"), r.stderr)

    def test_a_library_nobody_reviewed_stops_the_build(self):
        import build_exe
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "PIL"))
            for name in ("_imaging.cp313-win_amd64.pyd", "Image.py"):
                open(os.path.join(d, "PIL", name), "wb").close()
            self.assertEqual(build_exe.not_reviewed(d), [])
            open(os.path.join(d, "PIL", "_imagingft.cp313-win_amd64.pyd"), "wb").close()
            self.assertEqual(build_exe.not_reviewed(d), ["_imagingft"])


class PythonOrigin(unittest.TestCase):
    """The notices say the Python inside is python.org's: another distribution's build has other DLLs and other terms."""

    def test_only_the_official_build_is_taken(self):
        from python_origin import official_python
        self.assertTrue(official_python("3.13.9 (tags/v3.13.9:8183fa5, Oct 14 2025, 14:09:13) [MSC v.1944 64 bit (AMD64)]"))
        for other in ("3.13.9 | packaged by Anaconda, Inc. | (main, Oct 21 2025, 19:09:58) [MSC v.1929 64 bit (AMD64)]",
                      "3.13.9 | packaged by conda-forge | (main, Oct 21 2025) [MSC v.1944 64 bit (AMD64)]",
                      "3.13.9 (main, Oct 14 2025, 21:21:07) [MSC v.1944 64 bit (AMD64)]"):
            self.assertFalse(official_python(other), other)

    def test_no_dll_comes_from_the_path_of_this_pc(self):
        from python_origin import windows_only
        env = windows_only({"SystemRoot": r"C:\Windows", "Path": r"C:\conda;C:\conda\Library\bin;C:\Windows\System32", "TEMP": r"C:\t"})
        self.assertEqual({k: v for k, v in env.items() if k.upper() == "PATH"}, {"PATH": r"C:\Windows\System32;C:\Windows"})
        self.assertEqual(env["TEMP"], r"C:\t")


class Snapshot(unittest.TestCase):
    def test_the_class_names_of_the_game_stay_out(self):
        import make_snapshot
        with tempfile.TemporaryDirectory() as d:
            src, dst = os.path.join(d, "config"), os.path.join(d, "out")
            os.makedirs(src)
            for name in ("functions.tsv", "mt_classes.tsv"):
                with open(os.path.join(src, name), "w") as h:
                    h.write("x")
            make_snapshot.copy_tree(src, dst)
            self.assertEqual(os.listdir(dst), ["functions.tsv"])


class Credits(unittest.TestCase):
    def test_true_in_the_docker_tool_and_in_the_exe(self):
        from mh4g_build.messages import credits
        self.assertNotIn("no binary", credits())       # the .exe carries the compiled runtime
        self.assertIn("no game content", credits())


class ProjectCommit(unittest.TestCase):
    """SOURCES.txt promises the exact commit of our own source: the bundle has to carry it."""

    def git(self, repo, *args):
        ident = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
        return subprocess.run(["git", *ident, *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()

    def test_names_the_commit_and_marks_a_tree_with_changes(self):
        from project_commit import commit_text
        with tempfile.TemporaryDirectory() as d:
            self.git(d, "init", "-q")
            f = os.path.join(d, "a.txt")
            with open(f, "w") as h:
                h.write("1")
            self.git(d, "add", "a.txt")
            self.git(d, "commit", "-q", "-m", "t")
            sha = self.git(d, "rev-parse", "HEAD")
            self.assertIn(sha + "\n", commit_text(d))
            self.assertNotIn("NOT A RELEASE", commit_text(d))
            with open(f, "w") as h:
                h.write("2")
            self.assertIn("NOT A RELEASE", commit_text(d))

    def test_the_sources_point_at_it(self):
        self.assertIn("notices/COMMIT.txt", read("SOURCES.txt"))


if __name__ == "__main__":
    unittest.main()
