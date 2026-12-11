import hashlib
import os
import tempfile
import unittest

from mh4g_build import resources, winpipe
from mh4g_build.errors import Refusal


def write(path, data=b"x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


class JobsRuleTest(unittest.TestCase):
    def test_windows_rule_is_075_gb_per_job_after_a_2_gb_margin(self):
        self.assertEqual(resources.choose_jobs(32, 8, per_job_gb=0.75, margin_gb=2.0), 8)
        self.assertEqual(resources.choose_jobs(32, 16, per_job_gb=0.75, margin_gb=2.0), 18)
        self.assertEqual(resources.choose_jobs(32, 4, per_job_gb=0.75, margin_gb=2.0), 2)

    def test_cpus_still_cap_it_and_one_is_the_floor(self):
        self.assertEqual(resources.choose_jobs(4, 64, per_job_gb=0.75, margin_gb=2.0), 4)
        self.assertEqual(resources.choose_jobs(8, 1, per_job_gb=0.75, margin_gb=2.0), 1)

    def test_the_docker_rule_is_unchanged(self):
        self.assertEqual(resources.choose_jobs(32, 8), 5)

    def test_pick_jobs_honours_a_request_but_never_above_the_cpus(self):
        self.assertEqual(winpipe.pick_jobs(8, 16, requested=4), 4)
        self.assertEqual(winpipe.pick_jobs(8, 16, requested=99), 8)
        self.assertEqual(winpipe.pick_jobs(8, 16), 8)
        self.assertEqual(winpipe.pick_jobs(32, 8), 8)

    def test_a_request_below_one_is_refused(self):
        with self.assertRaises(Refusal):
            winpipe.pick_jobs(8, 16, requested=0)


class CrlfTest(unittest.TestCase):
    def test_crlf_becomes_lf_and_lone_cr_is_left_alone(self):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "a.c"), b"int a;\r\nint b;\r\n")
            write(os.path.join(d, "sub", "b.c"), b"x\r\ny\rz\n")
            write(os.path.join(d, "c.bin"), b"\x00\x01\r\n\x02")
            n = winpipe.normalise_crlf(d, suffixes=(".c", ".h", ".txt"))
            self.assertEqual(n, 2)
            self.assertEqual(open(os.path.join(d, "a.c"), "rb").read(), b"int a;\nint b;\n")
            self.assertEqual(open(os.path.join(d, "sub", "b.c"), "rb").read(), b"x\ny\rz\n")
            self.assertEqual(open(os.path.join(d, "c.bin"), "rb").read(), b"\x00\x01\r\n\x02")

    def test_a_second_pass_changes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "a.c"), b"a\r\n")
            winpipe.normalise_crlf(d, suffixes=(".c",))
            self.assertEqual(winpipe.normalise_crlf(d, suffixes=(".c",)), 0)


class TargetTest(unittest.TestCase):
    GB = 1 << 30

    def drive(self, letter, kind="removable", fs="FAT32", free=64 * 1 << 30):
        return {"letter": letter, "kind": kind, "fs": fs, "free": free}

    def test_only_removable_drives_with_room_and_a_fat_or_exfat_filesystem(self):
        ds = [self.drive("C", kind="fixed", fs="NTFS"), self.drive("E"), self.drive("F", free=1 * self.GB),
              self.drive("G", fs="NTFS"), self.drive("H", fs="exFAT")]
        got = [d["letter"] for d in winpipe.eligible_targets(ds, 3 * self.GB)]
        self.assertEqual(got, ["E", "H"])

    def test_no_drive_gives_an_empty_list(self):
        self.assertEqual(winpipe.eligible_targets([], 1), [])


class UserPlayTest(unittest.TestCase):
    def test_a_missing_user_play_is_created_empty(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(winpipe.ensure_user_play(d), "created")
            p = os.path.join(d, "switch", "mh4g", "native", "user-play")
            self.assertTrue(os.path.isdir(p))
            self.assertEqual(os.listdir(p), [])

    def test_an_existing_user_play_and_its_files_survive(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "switch", "mh4g", "native", "user-play", "sdmc", "save.dat")
            write(f, b"the player's save")
            self.assertEqual(winpipe.ensure_user_play(d), "kept")
            self.assertEqual(open(f, "rb").read(), b"the player's save")

    def test_a_file_named_user_play_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "switch", "mh4g", "native", "user-play"), b"x")
            with self.assertRaises(Refusal):
                winpipe.ensure_user_play(d)


class SyncGameTest(unittest.TestCase):
    def test_identical_files_are_skipped_and_different_ones_replaced(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            write(os.path.join(a, "code.bin"), b"AAAA")
            write(os.path.join(a, "romfs.bin"), b"BBBB")
            write(os.path.join(a, "icon.bin"), b"CCCC")
            write(os.path.join(b, "code.bin"), b"AAAA")        # same
            write(os.path.join(b, "romfs.bin"), b"BBBX")       # same size, other hash
            r = winpipe.sync_game(a, b)
            self.assertEqual(sorted(r["skipped"]), ["code.bin"])
            self.assertEqual(sorted(r["copied"]), ["icon.bin", "romfs.bin"])
            self.assertEqual(open(os.path.join(b, "romfs.bin"), "rb").read(), b"BBBB")

    def test_a_second_sync_copies_nothing(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            write(os.path.join(a, "x.bin"), b"1234")
            winpipe.sync_game(a, b)
            r = winpipe.sync_game(a, b)
            self.assertEqual(r["copied"], [])
            self.assertEqual(r["skipped"], ["x.bin"])

    def test_extra_files_in_the_target_are_left_alone(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            write(os.path.join(a, "x.bin"), b"1")
            write(os.path.join(b, "other.bin"), b"keep")
            winpipe.sync_game(a, b)
            self.assertEqual(open(os.path.join(b, "other.bin"), "rb").read(), b"keep")

    def test_a_copy_that_comes_out_different_is_an_error(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            write(os.path.join(a, "x.bin"), b"1")
            with self.assertRaises(Refusal):
                winpipe.sync_game(a, b, _corrupt=True)


class LayoutTest(unittest.TestCase):
    def test_the_sd_layout_names(self):
        p = winpipe.sd_layout("E:/")
        self.assertTrue(p["nro"].replace("\\", "/").endswith("switch/mh4g-genesis/mh4g-genesis.nro"))
        self.assertTrue(p["game"].replace("\\", "/").endswith("switch/mh4g/native/game"))
        self.assertTrue(p["user_play"].replace("\\", "/").endswith("switch/mh4g/native/user-play"))


class FrozenLinkTest(unittest.TestCase):
    def test_placeholders_are_replaced_and_unknown_ones_refused(self):
        t = ["g++", "-L{TOOLCHAIN}/libnx/lib", "{LIBCODE}", "-o", "{ELF}", "{PREBUILT}/lib/libx.a"]
        got = winpipe.link_args(t, {"TOOLCHAIN": "T", "LIBCODE": "c.a", "ELF": "o.elf", "PREBUILT": "P"})
        self.assertEqual(got, ["g++", "-LT/libnx/lib", "c.a", "-o", "o.elf", "P/lib/libx.a"])
        with self.assertRaises(KeyError):
            winpipe.link_args(["{NOPE}"], {})

    def test_compile_command_has_the_flags_the_game_code_needs(self):
        c = winpipe.compile_command("gcc", ["-O1", "-w"], ["-Ia"], "x.c", "x.o")
        self.assertEqual(c, ["gcc", "-O1", "-w", "-Ia", "-c", "x.c", "-o", "x.o"])


class MemberOrderTest(unittest.TestCase):
    def test_everything_sorted_by_name_and_the_pica_object_last(self):
        got = winpipe.member_order(["o/pica_native.o", "o/table.o", "o/rc_dll.o", "o/f2.o", "o/f1.o"])
        self.assertEqual([os.path.basename(x) for x in got], ["f1.o", "f2.o", "rc_dll.o", "table.o", "pica_native.o"])
