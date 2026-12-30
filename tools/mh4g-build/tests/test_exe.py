import argparse
import io
import os
import struct
import sys
import tempfile
import unittest

if os.name != "nt":
    raise unittest.SkipTest("the Windows program's own code")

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
             dry_run=False, payload=None, selftest_gui=False, textures=None, textures_only=False,
             replace_textures=False, exclude_dir=[], lang=None)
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


class CompilerTempTest(unittest.TestCase):
    def test_the_compiler_works_inside_the_folder_that_is_deleted(self):
        with tempfile.TemporaryDirectory() as d:
            w, r = os.path.join(d, "w"), mh4g_genesis.Runner()
            mh4g_genesis.run(ns(base="a", update="b", out=os.path.join(d, "o"), payload=os.path.join(d, "none"), work=w), log=lambda t: None, runner=r)
            self.assertEqual(r.temp, os.path.join(w, "tmp"))


class WorkFolderTest(unittest.TestCase):
    """--work names a folder that is DELETED at the end: one with somebody's files in it is never taken."""

    def test_a_folder_with_files_is_refused_and_kept(self):
        with tempfile.TemporaryDirectory() as d:
            w = os.path.join(d, "documents")
            os.makedirs(w)
            open(os.path.join(w, "thesis.txt"), "w").write("mine")
            refused = []
            rc = mh4g_genesis.run(ns(base="a", update="b", out=os.path.join(d, "o"), payload=os.path.join(d, "none"), work=w),
                                  log=lambda t: None, refused=refused.append)
            self.assertEqual((rc, refused[0].key), (2, "work-not-empty"))
            self.assertEqual(os.listdir(w), ["thesis.txt"])

    def test_what_an_interrupted_run_left_is_taken_again(self):
        with tempfile.TemporaryDirectory() as d:
            w = os.path.join(d, "w")
            os.makedirs(os.path.join(w, "gen"))
            open(os.path.join(w, mh4g_genesis.WORK_MARK), "w").close()
            mh4g_genesis.run(ns(base="a", update="b", out=os.path.join(d, "o"), payload=os.path.join(d, "none"), work=w), log=lambda t: None)
            self.assertFalse(os.path.exists(w))

    def test_an_empty_folder_of_the_player_stays(self):
        with tempfile.TemporaryDirectory() as d:
            w = os.path.join(d, "w")
            os.makedirs(w)
            mh4g_genesis.run(ns(base="a", update="b", out=os.path.join(d, "o"), payload=os.path.join(d, "none"), work=w), log=lambda t: None)
            self.assertEqual(os.listdir(w), [])


class SurpriseTest(unittest.TestCase):
    def test_an_error_nobody_expected_is_reported_and_is_status_1(self):
        with tempfile.TemporaryDirectory() as d:
            fake_payload(os.path.join(d, "p"))
            refused, lines = [], []
            old = mh4g_genesis.winbuild.Build.build
            mh4g_genesis.winbuild.Build.build = lambda self, *a, **k: (_ for _ in ()).throw(OSError(28, "No space left on device"))
            try:
                rc = mh4g_genesis.run(ns(base="a", update="b", out=os.path.join(d, "o"), payload=os.path.join(d, "p"), work=os.path.join(d, "w")),
                                      log=lines.append, refused=refused.append)
            finally:
                mh4g_genesis.winbuild.Build.build = old
            self.assertEqual((rc, refused[0].key), (1, "disk-full"))
            self.assertIn("No space left", "\n".join(lines))


class TexturesTest(unittest.TestCase):
    def pack(self, d):
        from tests import test_textures
        src = os.path.join(d, "mio.hdpk")
        open(src, "wb").write(test_textures.hdpk(4))
        return src

    def test_textures_alone_need_no_game_and_no_compiler(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "o")
            lines = []
            rc = mh4g_genesis.run(ns(textures=self.pack(d), textures_only=True, out=out, work=os.path.join(d, "w")), log=lines.append)
            self.assertEqual(rc, 0, "\n".join(lines))
            self.assertTrue(os.path.isfile(os.path.join(out, "sd", "switch", "mh4g", "native", "hdpack", "mio.hdpk")))
            self.assertIn("== the HD textures", lines)

    def test_a_bad_pack_is_refused_before_the_game_is_built(self):
        with tempfile.TemporaryDirectory() as d:
            fake_payload(os.path.join(d, "p"))
            built = []
            old = mh4g_genesis.winbuild.Build.build
            mh4g_genesis.winbuild.Build.build = lambda self, *a, **k: built.append(1)
            refused = []
            try:
                rc = mh4g_genesis.run(ns(base="a", update="b", textures=os.path.join(d, "none.zip"), out=os.path.join(d, "o"),
                                         payload=os.path.join(d, "p"), work=os.path.join(d, "w")), log=lambda t: None, refused=refused.append)
            finally:
                mh4g_genesis.winbuild.Build.build = old
            self.assertEqual((rc, refused[0].key, built), (2, "pack-missing", []))

    def test_textures_only_without_a_pack(self):
        self.assertEqual(mh4g_genesis.run(ns(textures_only=True, out="x"), log=lambda t: None), 2)


class ParserTest(unittest.TestCase):
    def test_texture_flags(self):
        a = mh4g_genesis.parser().parse_args(["--textures", "p.zip", "--textures-only", "--replace-textures", "--exclude-dir", "Xbox", "--out", "o"])
        self.assertEqual((a.textures, a.textures_only, a.replace_textures, a.exclude_dir), ("p.zip", True, True, ["Xbox"]))

    def test_flags(self):
        a = mh4g_genesis.parser().parse_args(["--base", "b", "--update", "u", "--sd", "E:", "--jobs", "4", "--dry-run"])
        self.assertEqual((a.base, a.update, a.sd, a.jobs, a.dry_run), ("b", "u", "E:", 4, True))
