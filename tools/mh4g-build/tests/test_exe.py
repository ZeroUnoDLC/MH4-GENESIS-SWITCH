import argparse
import io
import os
import struct
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "exe"))
import mh4g_genesis  # noqa: E402


def ncsd():
    h = bytearray(0x200); h[0x100:0x104] = b"NCSD"; struct.pack_into("<II", h, 0x120, 0x20, 0x1000)
    body = bytearray(0x20 * 0x200); body += bytes(0x200); body[0x20 * 0x200 + 0x18F] = 0x04
    return bytes(h) + bytes(body[0x200:])


def fake_payload(root):
    for rel in ("toolchain/devkitA64/bin/aarch64-none-elf-gcc.exe", "prebuilt/link.json", "snapshot/mh4u/tools/verify_ncch.py",
                "snapshot/native/tools/native/prepare_game.py", "snapshot/mh4n/tools/pica_native.py", "snapshot/emit_game.py"):
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").close()


def ns(**kw):
    d = dict(base=None, update=None, out=None, sd=None, jobs=None, allow_unknown_romfs=False, work=None, keep_work=False,
             dry_run=False, payload=None, selftest_gui=False)
    d.update(kw)
    return argparse.Namespace(**d)


class RunTest(unittest.TestCase):
    def run_args(self, **kw):
        lines = []
        rc = mh4g_genesis.run(ns(**kw), log=lines.append)
        return rc, "\n".join(lines)

    def test_exactly_one_target_is_needed(self):
        rc, out = self.run_args(base="a", update="b")
        self.assertEqual(rc, 2)
        rc, out = self.run_args(base="a", update="b", out="x", sd="E:")
        self.assertEqual(rc, 2)

    def test_an_incomplete_install_is_a_failure_not_a_bad_input(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out = self.run_args(base="a", update="b", out=os.path.join(d, "o"), payload=os.path.join(d, "none"),
                                    work=os.path.join(d, "w"), dry_run=True)
            self.assertEqual(rc, 1)
            self.assertIn("incomplete", out)

    def test_a_cartridge_image_as_the_update_is_refused_with_status_2(self):
        with tempfile.TemporaryDirectory() as d:
            fake_payload(os.path.join(d, "p"))
            b, u = os.path.join(d, "b.3ds"), os.path.join(d, "u.3ds")
            for f in (b, u):
                open(f, "wb").write(ncsd())
            rc, out = self.run_args(base=b, update=u, out=os.path.join(d, "o"), payload=os.path.join(d, "p"),
                                    work=os.path.join(d, "w"), dry_run=True)
            self.assertEqual(rc, 2)
            self.assertIn(".cia", out)

    def test_the_output_inside_the_programs_own_folder_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            fake_payload(os.path.join(d, "p"))
            rc, out = self.run_args(base="a", update="b", out=os.path.join(d, "p", "out"), payload=os.path.join(d, "p"),
                                    work=os.path.join(d, "w"))
            self.assertEqual(rc, 2)

    def test_the_work_folder_is_removed_after_a_refusal(self):
        with tempfile.TemporaryDirectory() as d:
            w = os.path.join(d, "w")
            self.run_args(base="a", update="b", out=os.path.join(d, "o"), payload=os.path.join(d, "none"), work=w)
            self.assertFalse(os.path.exists(w))


class ParserTest(unittest.TestCase):
    def test_flags(self):
        a = mh4g_genesis.parser().parse_args(["--base", "b", "--update", "u", "--sd", "E:", "--jobs", "4", "--dry-run"])
        self.assertEqual((a.base, a.update, a.sd, a.jobs, a.dry_run), ("b", "u", "E:", 4, True))
