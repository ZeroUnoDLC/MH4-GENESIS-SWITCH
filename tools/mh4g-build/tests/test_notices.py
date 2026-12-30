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

    def test_the_sources_have_no_open_question(self):
        text = read("SOURCES.txt")
        self.assertNotIn("to be confirmed", text)
        for tag in ("devkitA64_r30", "v4.12.0", "v1.13.1", "a5841f80f80567a15a27653ded53a50d565d28c9"):
            self.assertIn(tag, text)

    def test_nothing_personal(self):
        for name in os.listdir(NOTICES):
            self.assertIsNone(re.search(r"[A-Za-z]:[\\/]Users", read(name)), name)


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
