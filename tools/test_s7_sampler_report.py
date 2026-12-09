"""Tests of tools/s7_sampler_report.py with synthetic data: a made-up log of the sampler's lines (mh4n/sampler.h) and a made-up `nm -C -n --defined-only` listing."""
import os
import sys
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


if __name__ == "__main__":
    unittest.main()
