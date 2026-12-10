"""Tests of tools/s7_sampler_report.py with synthetic data: a made-up log of the sampler's lines (mh4n/sampler.h) and a made-up `nm -C -n --defined-only` listing."""
import contextlib
import io
import os
import random
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s7_sampler_report as rep  # noqa: E402

NM = """\
0000000000001000 T alpha::run(int)
0000000000001400 t beta_helper
0000000000002000 T gamma::compute(float const*, unsigned long)
0000000000003000 W delta
0000000000003800 B some_bss_object
0000000000004000 T tail_function
"""

LOG = """\
[12:00:00.000] [Info] Sampler: sampler: module base=0x7100000000 anchor=__start__ (the link puts it at offset 0: a bin's offset is its address less this)
[12:00:20.000] [Info] Sampler: sampler: thread=mh4n-render base=0x7100000000 samples=100 paused_fail=2 window=1 vblanks=1200 hz=1000 pc_bins=5 lr_bins=3 dropped=0 pause_us avg=40.0 max=300.0 (a sample: x) (game frame 900)
[12:00:20.000] [Info] Sampler: sampler: pc=0x1010 n=40
[12:00:20.000] [Info] Sampler: sampler: pc=0x1020 n=10
[12:00:20.000] [Info] Sampler: sampler: pc=0x2000 n=30
[12:00:20.000] [Info] Sampler: sampler: pc=0x3100 n=5
[12:00:20.000] [Info] Sampler: sampler: lr=0x1400 n=60
[12:00:20.000] [Info] Sampler: sampler: lr=0x2010 n=20
[12:00:40.000] [Info] Sampler: sampler: thread=mh4n-render base=0x7100000000 samples=100 paused_fail=0 window=2 vblanks=1200 hz=1000 pc_bins=2 lr_bins=1 dropped=0 pause_us avg=42.0 max=100.0 (a sample: x) (game frame 1800)
[12:00:40.000] [Info] Sampler: sampler: pc=0x1010 n=60
[12:00:40.000] [Info] Sampler: sampler: pc=0x4000 n=20
[12:00:40.000] [Info] Sampler: sampler: lr=0x2010 n=70
[12:00:40.000] [Info] Sampler: sampler: thread=mh4n-pica base=0x7100000000 samples=50 paused_fail=0 window=2 vblanks=1200 hz=1000 pc_bins=1 lr_bins=1 dropped=0 pause_us avg=30.0 max=90.0 (a sample: x)
[12:00:40.000] [Info] Sampler: sampler: pc=0x3000 n=50
[12:00:40.000] [Info] Sampler: sampler: lr=0x1000 n=50
some other line: pc=0x1010 n=999
"""


class ParseNm(unittest.TestCase):
    def test_keeps_the_code_symbols_sorted_and_skips_data(self):
        syms = rep.parse_nm(NM.splitlines())
        self.assertEqual([s[1] for s in syms], ["alpha::run(int)", "beta_helper", "gamma::compute(float const*, unsigned long)", "delta", "tail_function"])
        self.assertEqual(syms[0][0], 0x1000)

    def test_a_name_with_spaces_and_a_line_without_an_address(self):
        syms = rep.parse_nm(["                 U undefined_thing", "0000000000000100 T ns::f(unsigned int, int)", "garbage"])
        self.assertEqual(syms, [(0x100, "ns::f(unsigned int, int)")])


class Lookup(unittest.TestCase):
    def setUp(self):
        self.syms = rep.parse_nm(NM.splitlines())

    def test_an_offset_is_the_symbol_that_starts_at_or_before_it(self):
        self.assertEqual(rep.lookup(self.syms, 0x1000), "alpha::run(int)")
        self.assertEqual(rep.lookup(self.syms, 0x13F0), "alpha::run(int)")
        self.assertEqual(rep.lookup(self.syms, 0x1400), "beta_helper")
        self.assertEqual(rep.lookup(self.syms, 0x2010), "gamma::compute(float const*, unsigned long)")
        self.assertEqual(rep.lookup(self.syms, 0x4000), "tail_function")

    def test_below_the_first_symbol_is_unknown(self):
        self.assertEqual(rep.lookup(self.syms, 0x10), "?")

    def test_far_past_the_last_symbol_is_unknown(self):
        self.assertEqual(rep.lookup(self.syms, 0x4000 + 0x100000), "?")


class ParseLog(unittest.TestCase):
    def test_threads_windows_and_bins(self):
        data = rep.parse_log(LOG.splitlines())
        render = data["mh4n-render"]
        self.assertEqual(render.samples, 200)
        self.assertEqual(render.paused_fail, 2)
        self.assertEqual(render.windows, 2)
        self.assertEqual(render.pc[0x1010], 100)  # 40 + 60: summed over the windows
        self.assertEqual(render.pc[0x4000], 20)
        self.assertEqual(render.lr[0x2010], 90)
        pica = data["mh4n-pica"]
        self.assertEqual(pica.samples, 50)
        self.assertEqual(pica.pc[0x3000], 50)

    def test_a_line_that_is_not_the_samplers_is_ignored_and_a_bin_before_any_header_too(self):
        data = rep.parse_log(["sampler: pc=0x10 n=5", "junk"] + LOG.splitlines())
        self.assertNotIn(0x10, data["mh4n-render"].pc)
        self.assertEqual(data["mh4n-render"].samples, 200)

    def test_the_module_base(self):
        self.assertEqual(rep.parse_base(LOG.splitlines()), 0x7100000000)
        self.assertIsNone(rep.parse_base(["nothing"]))


class Report(unittest.TestCase):
    def test_functions_by_share_for_pc_and_lr(self):
        syms = rep.parse_nm(NM.splitlines())
        data = rep.parse_log(LOG.splitlines())
        rows = rep.by_function(syms, data["mh4n-render"].pc, data["mh4n-render"].samples)
        # alpha: 0x1010 (100) + 0x1020 (10) = 110 of 200; gamma: 0x2000 (30); delta: 0x3100 (5); tail: 0x4000 (20); the rest is unlisted
        self.assertEqual(rows[0], ("alpha::run(int)", 110, 55.0))
        self.assertEqual(rows[1][0], "gamma::compute(float const*, unsigned long)")
        self.assertEqual(rows[1][1], 30)
        self.assertEqual(rows[2], ("tail_function", 20, 10.0))
        self.assertEqual(rows[3], ("delta", 5, 2.5))
        self.assertEqual(rows[-1][0], "(bins not listed)")
        self.assertEqual(rows[-1][1], 200 - 165)
        self.assertEqual(sum(r[1] for r in rows), 200)

    def test_the_text_names_each_thread_and_both_tables(self):
        syms = rep.parse_nm(NM.splitlines())
        data = rep.parse_log(LOG.splitlines())
        text = rep.report(data, syms, top=2)
        self.assertIn("mh4n-render", text)
        self.assertIn("mh4n-pica", text)
        self.assertIn("pc (where the thread was)", text)
        self.assertIn("lr (who called)", text)
        self.assertIn("55.0%", text)
        self.assertIn("alpha::run(int)", text)
        # top=2: the third function of the render's pc table is not listed
        render = text.split("mh4n-pica")[0]
        self.assertNotIn("delta", render.split("lr (who called)")[0])

    def test_one_thread_only(self):
        syms = rep.parse_nm(NM.splitlines())
        data = rep.parse_log(LOG.splitlines())
        text = rep.report(data, syms, top=5, only="mh4n-pica")
        self.assertIn("mh4n-pica", text)
        self.assertNotIn("mh4n-render", text)

    def test_no_samples_is_said(self):
        self.assertIn("no sampler lines", rep.report({}, [], top=5))


# ---- (S7-07, 0153) the base from the code, the chains, the windows, the callers ----------------------------------------------------------------------------

BL = 0x94000010  # bl +0x40
BLR = 0xD63F0100  # blr x8
NOP = 0xD503201F
RET = 0xD65F03C0


def make_elf(words, vaddr=0, offset=0x100):
    """A minimal ELF64 (aarch64) with one executable PT_LOAD holding `words` (little-endian u32) at `vaddr`, file offset `offset`."""
    code = b"".join(struct.pack("<I", w) for w in words)
    ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8)
    header = ident + struct.pack("<HHIQQQIHHHHHH", 2, 0xB7, 1, vaddr, 64, 0, 0, 64, 56, 1, 0, 0, 0)
    phdr = struct.pack("<IIQQQQQQ", 1, 5, offset, vaddr, vaddr, len(code), len(code), 0x1000)
    blob = header + phdr
    blob += bytes(offset - len(blob)) + code
    return blob


def code_with_calls_at(size_words, call_word_indexes):
    words = [NOP] * size_words
    for k, i in enumerate(call_word_indexes):
        words[i] = BL if k % 2 == 0 else BLR
    return words


class CallTest(unittest.TestCase):
    def test_bl_and_blr_are_calls_and_other_words_are_not(self):
        self.assertTrue(rep.is_call(BL))
        self.assertTrue(rep.is_call(0x97FFFFFF))  # bl -4
        self.assertTrue(rep.is_call(BLR))
        self.assertTrue(rep.is_call(0xD63F0000))
        self.assertFalse(rep.is_call(NOP))
        self.assertFalse(rep.is_call(RET))
        self.assertFalse(rep.is_call(0x14000010))  # b (not bl)
        self.assertFalse(rep.is_call(0xD61F0100))  # br
        self.assertFalse(rep.is_call(0xD63F0105))  # blr with the wrong low bits


class ElfCode(unittest.TestCase):
    def test_words_are_read_by_virtual_address_from_the_executable_segment(self):
        code = rep.load_code(make_elf([NOP, BL, RET, BLR], vaddr=0x2000))
        self.assertEqual(code.word(0x2000), NOP)
        self.assertEqual(code.word(0x2004), BL)
        self.assertEqual(code.word(0x200C), BLR)
        self.assertIsNone(code.word(0x2010))
        self.assertIsNone(code.word(0x1FFC))
        self.assertIsNone(code.word(0x2002))  # (not aligned)
        self.assertEqual(code.size, 0x10)

    def test_not_an_elf_is_refused(self):
        with self.assertRaises(ValueError):
            rep.load_code(b"not an elf at all" * 10)


def call_positions(count=900, size=8192, seed=7):
    """Where the calls are in the synthetic code: scattered (a regular pattern would fit the base shifted by a few pages as well)."""
    return sorted(random.Random(seed).sample(range(size), count))


class FindBase(unittest.TestCase):
    def setUp(self):
        self.positions = call_positions()
        self.code = rep.load_code(make_elf(code_with_calls_at(8192, self.positions)))

    def bins(self, base, width):
        # LR bins: the start of the bin that holds the return address after the call at word i (the address is call + 4)
        out = {}
        for k, i in enumerate(self.positions[:60]):
            lr = base + (i + 1) * 4
            out[(lr // width) * width] = 100 - k
        return out

    def test_the_base_is_found_from_the_bins_that_follow_a_call_with_16_byte_bins(self):
        base = 0x4DD5380000
        found, score, other = rep.find_base(self.bins(base, 16), self.code, 16)
        self.assertEqual(found, base)
        self.assertAlmostEqual(score, 1.0)
        self.assertLess(other, 0.9)

    def test_the_base_is_found_with_4_byte_bins(self):
        base = 0x4DD539C000
        found, score, other = rep.find_base(self.bins(base, 4), self.code, 4)
        self.assertEqual(found, base)
        self.assertAlmostEqual(score, 1.0)

    def test_offsets_already_from_the_base_give_base_zero(self):
        found, score, _ = rep.find_base(self.bins(0, 4), self.code, 4)
        self.assertEqual(found, 0)
        self.assertAlmostEqual(score, 1.0)

    def test_bins_that_follow_nothing_give_no_base(self):
        data = {0x4DD5380000 + 0x5000 + 16 * i: 10 for i in range(40)}
        words = [NOP] * 8192
        code = rep.load_code(make_elf(words))
        found, score, _ = rep.find_base(data, code, 16)
        self.assertLess(score, 0.9)


LOG2 = """\
[Info] Sampler: sampler: module base=0x7100000000 from=_start _start=0x7100000000 query=0x7100000000 agree=yes (page-aligned and not zero)
[Info] Sampler: sampler: thread=mh4n-render base=0x7100000000 samples=100 paused_fail=0 window=1 vblanks=1200 hz=1000 pc_bins=2 lr_bins=2 dropped=0 bin=4 depth=4 chains=3 chain_dropped=0 pause_us avg=40.0 max=300.0 (a sample: x)
[Info] Sampler: sampler: pc=0x3000 n=60
[Info] Sampler: sampler: pc=0x1010 n=40
[Info] Sampler: sampler: lr=0x1404 n=100
[Info] Sampler: sampler: chain n=50 0x3000|0x1404|0x2008|0x4010
[Info] Sampler: sampler: chain n=30 0x3000|0x1404|0x1010
[Info] Sampler: sampler: chain n=20 0x1010|0x4004
[Info] Sampler: sampler: thread=mh4n-render base=0x7100000000 samples=80 paused_fail=0 window=2 vblanks=1200 hz=1000 pc_bins=1 lr_bins=1 dropped=0 bin=4 depth=4 chains=1 chain_dropped=0 pause_us avg=40.0 max=300.0 (a sample: x)
[Info] Sampler: sampler: pc=0x3000 n=80
[Info] Sampler: sampler: lr=0x1404 n=80
[Info] Sampler: sampler: chain n=80 0x3000|0x1404|0x2008
"""

NM2 = """\
0000000000001000 T mh4n::gpu::Draw(int)
0000000000001400 T rmutexLock
0000000000002000 T mh4n::gpu::Caller(int)
0000000000003000 T mutexLock
0000000000004000 T malloc
"""


class ChainsAndWindows(unittest.TestCase):
    def test_chains_are_parsed_per_thread_and_windows_add_up(self):
        data = rep.parse_log(LOG2.splitlines())
        render = data["mh4n-render"]
        self.assertEqual(render.bin_bytes, 4)
        self.assertEqual(render.chains[(0x3000, 0x1404, 0x2008, 0x4010)], 50)
        self.assertEqual(render.chains[(0x3000, 0x1404, 0x2008)], 80)
        self.assertEqual(render.chains[(0x1010, 0x4004)], 20)
        self.assertEqual(render.samples, 180)

    def test_a_log_without_a_bin_field_has_16_byte_bins(self):
        data = rep.parse_log(LOG.splitlines())
        self.assertEqual(data["mh4n-render"].bin_bytes, 16)
        self.assertEqual(len(data["mh4n-render"].chains), 0)

    def test_windows_pick_the_windows_of_each_thread(self):
        only2 = rep.parse_log(LOG2.splitlines(), windows=(2, 2))["mh4n-render"]
        self.assertEqual(only2.samples, 80)
        self.assertEqual(only2.windows, 1)
        self.assertEqual(only2.pc[0x3000], 80)
        self.assertNotIn(0x1010, only2.pc)
        self.assertEqual(sum(only2.chains.values()), 80)
        first = rep.parse_log(LOG2.splitlines(), windows=(1, 1))["mh4n-render"]
        self.assertEqual(first.samples, 100)
        self.assertEqual(len(first.chains), 3)
        none = rep.parse_log(LOG2.splitlines(), windows=(5, 9))
        self.assertEqual(none["mh4n-render"].samples if "mh4n-render" in none else 0, 0)

    def test_the_windows_argument(self):
        self.assertEqual(rep.parse_windows("2-4"), (2, 4))
        self.assertEqual(rep.parse_windows("3"), (3, 3))
        for bad in ("a-b", "4-2", "", "1-2-3", "0-1"):
            with self.assertRaises(ValueError):
                rep.parse_windows(bad)


class ChainsReport(unittest.TestCase):
    def setUp(self):
        self.syms = rep.parse_nm(NM2.splitlines())
        self.data = rep.parse_log(LOG2.splitlines())["mh4n-render"]

    def test_a_chain_is_symbolized_from_the_pc_up(self):
        text = rep.chains_report({"mh4n-render": self.data}, self.syms, top=2)
        self.assertIn("mh4n-render", text)
        self.assertIn("mutexLock < rmutexLock < mh4n::gpu::Caller(int)", text)
        lines = [l for l in text.splitlines() if "mutexLock" in l]
        self.assertTrue(lines[0].lstrip().startswith("44.4%") or "80" in lines[0])
        self.assertNotIn("(int) < malloc", text.split("\n")[0])

    def test_callers_of_a_function_are_the_first_frame_above_it_that_is_ours(self):
        rows = rep.callers_of(self.data, self.syms, "mutexLock", r"mh4n::")
        # chains with mutexLock: 50 (via rmutexLock, then Caller) + 30 (rmutexLock, then Draw) + 80 (rmutexLock, Caller)
        self.assertEqual(dict((r[0], r[1]) for r in rows), {"mh4n::gpu::Caller(int)": 130, "mh4n::gpu::Draw(int)": 30})
        self.assertEqual(rows[0][0], "mh4n::gpu::Caller(int)")
        self.assertAlmostEqual(rows[0][2], 100.0 * 130 / 160)

    def test_a_chain_that_ends_before_our_code_is_counted_apart(self):
        rows = rep.callers_of(self.data, self.syms, "malloc", r"mh4n::")
        # malloc is the last frame of the chain of 50 and of the chain of 20 (pc 0x1010 is Draw, the lr 0x4004 is malloc): nothing of ours above it
        self.assertEqual(rows, [("(no frame of ours above it)", 70, 100.0)])

    def test_a_function_that_is_in_no_chain_has_no_rows(self):
        self.assertEqual(rep.callers_of(self.data, self.syms, "nowhere", r"mh4n::"), [])


class Cli(unittest.TestCase):
    def run_cli(self, args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = rep.main(args)
        return rc, out.getvalue()

    def test_base_auto_reads_a_log_with_absolute_addresses(self):
        positions = call_positions(1500)
        elf = make_elf(code_with_calls_at(8192, positions))
        base = 0x4DD538C000
        # a log whose offsets are absolute addresses (base=0x0 printed), 16-byte bins, no chains: the 0149 format
        lines = ["[Info] Sampler: sampler: module base=0x0 anchor=__start__",
                 "[Info] Sampler: sampler: thread=mh4n-render base=0x0 samples=1000 paused_fail=0 window=1 vblanks=1200 hz=1000 pc_bins=1 lr_bins=40 dropped=0 pause_us avg=1.0 max=2.0 (x)",
                 "[Info] Sampler: sampler: pc=0x%x n=1000" % (base + 0x40)]
        for k in range(40):
            lr = base + (positions[k] + 1) * 4
            lines.append("[Info] Sampler: sampler: lr=0x%x n=%d" % ((lr // 16) * 16, 100 - k))
        nm = "0000000000000000 T start_fn\n0000000000000040 T target_fn\n"
        with tempfile.TemporaryDirectory() as d:
            paths = {}
            for name, data in (("log", "\n".join(lines) + "\n"), ("nm", nm)):
                paths[name] = os.path.join(d, name)
                with open(paths[name], "w", encoding="utf-8") as f:
                    f.write(data)
            paths["elf"] = os.path.join(d, "elf")
            with open(paths["elf"], "wb") as f:
                f.write(elf)
            rc, text = self.run_cli([paths["log"], "--nm", paths["nm"], "--base", "auto", "--elf", paths["elf"]])
            self.assertEqual(rc, 0)
            self.assertIn("base auto: 0x4dd538c000", text)
            self.assertIn("target_fn", text)
            rc, text = self.run_cli([paths["log"], "--nm", paths["nm"], "--base", "auto"])
            self.assertEqual(rc, 2)  # (--elf is needed)
            rc, text = self.run_cli([paths["log"], "--nm", paths["nm"], "--base", "0x%x" % base])
            self.assertEqual(rc, 0)
            self.assertIn("target_fn", text)


if __name__ == "__main__":
    unittest.main()
