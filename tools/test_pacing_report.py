"""Tests of tools/pacing_report.py on synthetic traces only (no run data).

Run: python -I tools/test_pacing_report.py
"""
import io
import os
import struct
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pacing_report as pr  # noqa: E402

# the Kind numbers of mh4n/pacing_trace.h
FRAME_START, LIMITER_IN, LIMITER_OUT, VBLANK, SWAP_APPLIED, PUBLISH = 1, 2, 3, 4, 5, 6
SLEEP, RENDER_FRAME, RENDER_PACE, RENDER_GPU, QUEUE_WAIT = 12, 13, 16, 30, 31
PUBLISH_SWAP, SWAP_COUNT, LIST_IN, LIST_OUT, GUEST_IDLE = 48, 49, 59, 60, 61

P_NS = 16_666_000  # the VBlank period of the synthetic grid: 16 666 us
BASE = 5_000_000_000  # the first mark's CLOCK_MONOTONIC time


def pack(entries):
    return b"".join(struct.pack("<QII", ns, kind, value) for ns, kind, value in entries)


def grid_trace(pattern, publish_us=None, extras=()):
    """VBlanks every P_NS; frame k (kSwapApplied + kSwapCount) at the VBlank that ends the first
    sum(pattern[:k]) VBlanks, where pattern[k] is the VBlanks frame k takes. publish_us[k]: the latency
    in us of the publish of swap k+1. extras: more entries."""
    entries = []
    total = sum(pattern)
    for v in range(1, total + 1):
        entries.append((BASE + v * P_NS, VBLANK, v))
    v = 0
    for k, n in enumerate(pattern, start=1):
        v += n
        t = BASE + v * P_NS
        entries.append((t + 1000, SWAP_APPLIED, 0))
        entries.append((t + 1000, SWAP_COUNT, k))
        lat = 5000 if publish_us is None else publish_us[k - 1]
        entries.append((t + 1000 + lat * 1000, PUBLISH, k))  # (lat us after the swap mark)
        entries.append((t + 1000 + lat * 1000, PUBLISH_SWAP, k))
    entries.extend(extras)
    entries.sort(key=lambda e: e[0])
    return entries


# 100 frames: 40 of 2 VBlanks and 60 of 3, 260 VBlanks in all
MIX = ([2, 3, 3] * 20) + ([2, 3] * 20)
assert MIX.count(2) == 40 and MIX.count(3) == 60 and len(MIX) == 100


class ParseTests(unittest.TestCase):
    def test_reads_entries(self):
        e = pr.parse_trace(pack([(10, 4, 1), (20, 5, 0)]))
        self.assertEqual([tuple(x) for x in e], [(10, 4, 1), (20, 5, 0)])

    def test_partial_last_record_is_ignored(self):
        data = pack([(10, 4, 1), (20, 5, 0)]) + b"\x01\x02\x03\x04\x05\x06\x07"
        e = pr.parse_trace(data)
        self.assertEqual(len(e), 2)
        r = pr.analyze(e, from_s=0.0)  # must not crash
        self.assertIsInstance(pr.format_report(r), str)

    def test_empty_trace(self):
        e = pr.parse_trace(b"")
        self.assertEqual(e, [])
        r = pr.analyze(e)
        self.assertIn("empty", pr.format_report(r).lower())

    def test_unfilled_entries_are_skipped(self):
        e = pr.parse_trace(pack([(10, 4, 1), (0, 0, 0), (20, 5, 0)]))
        self.assertEqual(len(e), 2)


class FullBufferTests(unittest.TestCase):
    def test_total_marks_are_reported(self):
        r = pr.analyze(grid_trace(MIX), from_s=0.0)
        self.assertEqual(r["total"], len(grid_trace(MIX)))
        self.assertIn("marks in the file", pr.format_report(r))

    def test_a_full_buffer_is_warned_about(self):
        # 16 MB = 1 Mi marks: the marks after that are dropped, so the end of the run is missing
        entries = [(BASE + i * 1000, VBLANK, i) for i in range(1 << 20)]
        text = pr.format_report(pr.analyze(entries, from_s=0.0))
        self.assertIn("BUFFER FULL", text)
        self.assertNotIn("BUFFER FULL", pr.format_report(pr.analyze(grid_trace(MIX), from_s=0.0)))


class WindowTests(unittest.TestCase):
    def test_default_window_skips_the_first_60_percent(self):
        entries = [(BASE + int(i * 1e8), VBLANK, i) for i in range(101)]  # 10 s of marks
        r = pr.analyze(entries)
        self.assertAlmostEqual(r["window"]["from_s"], 6.0, places=3)
        self.assertAlmostEqual(r["window"]["to_s"], 10.0, places=3)
        self.assertAlmostEqual(r["window"]["run_s"], 10.0, places=3)

    def test_explicit_window(self):
        entries = [(BASE + int(i * 1e8), VBLANK, i) for i in range(101)]
        r = pr.analyze(entries, from_s=2.0, to_s=3.0)
        self.assertAlmostEqual(r["window"]["from_s"], 2.0, places=3)
        self.assertEqual(r["counts"][VBLANK], 11)  # 2.0 ... 3.0 inclusive
        self.assertEqual(r["counts_all"][VBLANK], 101)


def frame_trace(n, step_ns=10_000_000, extras=()):
    """n kFrameStart marks (values 1..n, one every step_ns) and a VBlank between each pair."""
    e = [(BASE + (i - 1) * step_ns, FRAME_START, i) for i in range(1, n + 1)]
    e += [(BASE + (i - 1) * step_ns + step_ns // 2, VBLANK, i) for i in range(1, n + 1)]
    e += list(extras)
    return sorted(e)


class FrameWindowTests(unittest.TestCase):
    def test_default_window_starts_at_game_frame_2400(self):
        r = pr.analyze(frame_trace(3000))
        w = r["window"]
        self.assertEqual(w["basis"], "frames")
        self.assertEqual(w["from_frame"], 2400)
        self.assertEqual(w["to_frame"], 3000)
        self.assertAlmostEqual(w["from_s"], 23.99, places=3)
        self.assertAlmostEqual(w["to_s"], 29.995, places=3)  # (the end of the run: a VBlank follows the last frame)
        self.assertEqual(r["counts"][FRAME_START], 601)

    def test_frame_range(self):
        r = pr.analyze(frame_trace(3000), from_frame=100, to_frame=200)
        w = r["window"]
        self.assertEqual((w["from_frame"], w["to_frame"]), (100, 200))
        self.assertEqual(r["counts"][FRAME_START], 101)
        self.assertAlmostEqual(w["from_s"], 0.99, places=3)
        self.assertAlmostEqual(w["to_s"], 1.99, places=3)

    def test_first_frame_at_or_after_and_last_at_or_before(self):
        entries = [(BASE + i * 10_000_000, FRAME_START, v) for i, v in enumerate([10, 20, 30, 40, 50])]
        w = pr.analyze(entries, from_frame=15, to_frame=45)["window"]
        self.assertEqual((w["from_frame"], w["to_frame"]), (20, 40))

    def test_seconds_override_the_frames(self):
        w = pr.analyze(frame_trace(3000), from_s=1.0, to_s=2.0)["window"]
        self.assertAlmostEqual(w["from_s"], 1.0, places=3)
        self.assertAlmostEqual(w["to_s"], 2.0, places=3)
        self.assertEqual(w["basis"], "seconds")
        self.assertEqual((w["from_frame"], w["to_frame"]), (101, 201))

    def test_fallback_when_the_run_is_shorter_than_frame_2400(self):
        w = pr.analyze(frame_trace(1000))["window"]
        self.assertEqual(w["basis"], "time fraction")
        self.assertAlmostEqual(w["from_s"], 0.6 * w["run_s"], places=3)

    def test_fallback_without_kframestart(self):
        entries = [(BASE + int(i * 1e8), VBLANK, i) for i in range(101)]
        w = pr.analyze(entries)["window"]
        self.assertEqual(w["basis"], "time fraction")
        self.assertIsNone(w["from_frame"])

    def test_report_names_the_window_in_seconds_and_frames(self):
        text = pr.format_report(pr.analyze(frame_trace(3000)))
        self.assertIn("game frames 2400 .. 3000", text)
        self.assertIn("23.990", text)
        text = pr.format_report(pr.analyze([(BASE + int(i * 1e8), VBLANK, i) for i in range(101)]))
        self.assertIn("time fraction", text)

    def test_cli_options(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "t.bin")
            with open(path, "wb") as f:
                f.write(pack(frame_trace(3000)))
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = pr.main([path, "--from-frame", "500", "--to-frame", "600"])
        self.assertEqual(rc, 0)
        self.assertIn("game frames 500 .. 600", buf.getvalue())


class GridTests(unittest.TestCase):
    def setUp(self):
        self.r = pr.analyze(grid_trace(MIX), from_s=0.0)

    def test_vblank_period_and_jitter(self):
        v = self.r["vblank"]
        self.assertEqual(v["n"], 260)
        self.assertAlmostEqual(v["period_us"], 16666.0, places=1)
        self.assertAlmostEqual(v["jitter_us"], 0.0, places=1)
        self.assertEqual(v["gaps"], 0)

    def test_vblank_jitter_is_seen(self):
        shifted = []
        n = 0
        for ns, kind, value in grid_trace(MIX):
            if kind == VBLANK:
                n += 1
                ns += 2_000_000 if n % 2 else 0  # every other VBlank 2 ms late
            shifted.append((ns, kind, value))
        v = pr.analyze(sorted(shifted), from_s=0.0)["vblank"]
        self.assertGreater(v["jitter_us"], 500.0)

    def test_frames_in_vblanks(self):
        f = self.r["frames"]
        self.assertEqual(f["source"], "kSwapApplied")
        self.assertEqual(f["n"], 99)  # 100 frame marks, 99 intervals
        self.assertEqual(f["hist"][1] + f["hist"][4], 0)
        self.assertEqual(f["hist"][2] + f["hist"][3], 99)
        self.assertEqual(f["hist"][2], MIX[1:].count(2))
        self.assertEqual(f["hist"][3], MIX[1:].count(3))

    def test_fps_from_the_grid(self):
        f = self.r["frames"]
        vblanks = sum(MIX[1:])
        expected = 99 / (vblanks * P_NS / 1e9)
        self.assertAlmostEqual(f["fps"], expected, delta=0.05)
        self.assertAlmostEqual(f["mean_vblanks"], vblanks / 99, places=3)

    def test_four_or_more_vblanks_bucket(self):
        r = pr.analyze(grid_trace([2, 5, 4, 2, 1]), from_s=0.0)
        h = r["frames"]["hist"]
        self.assertEqual((h[1], h[2], h[3], h[4]), (1, 1, 0, 2))

    def test_frame_start_is_the_fallback(self):
        entries = [(ns, FRAME_START if k == SWAP_APPLIED else k, v) for ns, k, v in grid_trace(MIX)
                   if k != SWAP_COUNT]
        f = pr.analyze(entries, from_s=0.0)["frames"]
        self.assertEqual(f["source"], "kFrameStart")
        self.assertEqual(f["hist"][2] + f["hist"][3], 99)

    def test_counts_per_kind(self):
        c = self.r["counts"]
        self.assertEqual(c[VBLANK], 260)
        self.assertEqual(c[SWAP_APPLIED], 100)
        self.assertEqual(c[PUBLISH], 100)
        self.assertNotIn(RENDER_FRAME, c)


class RendererTests(unittest.TestCase):
    def setUp(self):
        extras = []
        t = BASE
        for i in range(100):
            t += 30_000_000
            extras.append((t, RENDER_FRAME, 20000 + i * 100))
            extras.append((t, RENDER_PACE, 11000))
            extras.append((t, RENDER_GPU, 28000))
        self.r = pr.analyze(grid_trace(MIX, extras=extras), from_s=0.0)

    def test_per_frame_percentiles(self):
        rf = self.r["render"]["frame"]
        self.assertEqual(rf["n"], 100)
        self.assertAlmostEqual(rf["p50"], 24950, places=0)
        self.assertEqual(rf["p95"], 29400)
        self.assertEqual(self.r["render"]["pace"]["p50"], 11000)
        self.assertEqual(self.r["render"]["pace"]["p95"], 11000)
        self.assertEqual(self.r["render"]["gpu"]["p50"], 28000)

    def test_sums(self):
        rd = self.r["render"]
        self.assertAlmostEqual(rd["gpu"]["sum"], 100 * 28000)
        self.assertAlmostEqual(rd["frame"]["sum"], sum(20000 + i * 100 for i in range(100)))
        self.assertGreater(rd["gpu_busy_pct"], 0)
        self.assertGreater(rd["frame_busy_pct"], 0)

    def test_absent_kinds_are_reported_as_absent(self):
        r = pr.analyze(grid_trace(MIX), from_s=0.0)
        self.assertEqual(r["render"]["frame"]["n"], 0)
        text = pr.format_report(r)
        self.assertIn("kRenderFrame", text)
        self.assertIn("absent", text)


class PublishTests(unittest.TestCase):
    def test_latency_after_the_swap_and_missed_vblanks(self):
        lat = [5000] * 100
        for k in range(0, 100, 10):
            lat[k] = 20000  # more than a period (16 666 us): missed the next VBlank
        p = pr.analyze(grid_trace(MIX, publish_us=lat), from_s=0.0)["publish"]
        self.assertEqual(p["n"], 100)
        self.assertEqual(p["p50_us"], 5000)
        self.assertEqual(p["max_us"], 20000)
        self.assertEqual(p["missed"], 10)
        self.assertAlmostEqual(p["missed_pct"], 10.0, places=3)

    def test_unpublished_swaps_are_counted(self):
        entries = [e for e in grid_trace(MIX) if not (e[1] in (PUBLISH, PUBLISH_SWAP) and e[2] > 90)]
        p = pr.analyze(entries, from_s=0.0)["publish"]
        self.assertEqual(p["n"], 90)
        self.assertEqual(p["unpublished"], 10)


class ListTests(unittest.TestCase):
    def test_list_recording_times(self):
        extras = []
        t = BASE + 1_000_000
        for i in range(50):
            dur = 3000 if i % 2 == 0 else 5000
            extras.append((t, LIST_IN, 400))
            extras.append((t + dur * 1000, LIST_OUT, 12))
            t += 20_000_000
        li = pr.analyze(grid_trace(MIX, extras=extras), from_s=0.0)["lists"]
        self.assertEqual(li["n"], 50)
        self.assertEqual(li["p50_us"], 4000)  # median of 25 x 3000 and 25 x 5000
        self.assertEqual(li["p95_us"], 5000)
        self.assertEqual(li["max_us"], 5000)
        self.assertEqual(li["sum_us"], 25 * 3000 + 25 * 5000)
        self.assertEqual(li["draws_sum"], 50 * 12)


class GameThreadTests(unittest.TestCase):
    def setUp(self):
        extras = []
        # a queue wait of 8000 us in the middle of each frame of 3 VBlanks, none in the frames of 2
        v = 0
        for n in MIX:
            if n == 3:
                extras.append((BASE + (v + 1) * P_NS + 3_000_000, QUEUE_WAIT, 8000))
            v += n
        t = BASE + 100_000_000
        for _ in range(10):  # idle pairs of 2000 us
            extras.append((t, GUEST_IDLE, 1))
            extras.append((t + 2_000_000, GUEST_IDLE, 0))
            t += 50_000_000
        t = BASE + 120_000_000
        for _ in range(20):  # the limiter: 4000 us in, with a 3000 us sleep in it
            extras.append((t, LIMITER_IN, 0))
            extras.append((t + 500_000, SLEEP, 3000))
            extras.append((t + 4_000_000, LIMITER_OUT, 0))
            t += 30_000_000
        self.r = pr.analyze(grid_trace(MIX, extras=extras), from_s=0.0)

    def test_queue_wait(self):
        q = self.r["game"]["queue_wait"]
        self.assertEqual(q["n"], 60)
        self.assertEqual(q["sum_us"], 60 * 8000)
        self.assertEqual(q["p50_us"], 8000)
        w = self.r["window"]
        self.assertAlmostEqual(q["us_per_s"], q["sum_us"] / (w["to_s"] - w["from_s"]), delta=1.0)
        self.assertAlmostEqual(q["us_per_frame"], q["sum_us"] / 99, delta=200.0)

    def test_queue_wait_by_frame_length(self):
        b = self.r["frames"]["by_vblanks"]
        self.assertAlmostEqual(b[3]["queue_wait_us"], 8000, delta=200)
        self.assertEqual(b[2]["queue_wait_us"], 0)

    def test_per_game_frame_distribution(self):
        pf = self.r["frames"]["per_frame"]["queue_wait_us"]
        self.assertEqual(pf["n"], 99)
        self.assertEqual(pf["p50"], 8000)
        self.assertEqual(pf["p95"], 8000)

    def test_guest_idle_pairs(self):
        i = self.r["game"]["idle"]
        self.assertEqual(i["n"], 10)
        self.assertEqual(i["sum_us"], 20000)
        self.assertEqual(i["p50_us"], 2000)

    def test_limiter(self):
        lim = self.r["game"]["limiter"]
        self.assertEqual(lim["n"], 20)
        self.assertEqual(lim["p50_us"], 4000)
        self.assertEqual(lim["sleep_sum_us"], 20 * 3000)


class DumpTests(unittest.TestCase):
    def test_timeline_lines(self):
        entries = [(BASE, VBLANK, 1), (BASE + 1_200_000_000, QUEUE_WAIT, 777), (BASE + 1_300_000_000, VBLANK, 2),
                   (BASE + 2_000_000_000, VBLANK, 3)]
        text = pr.dump(entries, 1.0, 0.5)
        body = [ln for ln in text.splitlines() if "kQueueWait" in ln or "kVBlank" in ln]
        self.assertEqual(len(body), 2)
        self.assertIn("200.000", body[0])
        self.assertIn("kQueueWait", body[0])
        self.assertIn("777", body[0])
        self.assertIn("300.000", body[1])

    def test_unknown_kind_is_named_by_number(self):
        text = pr.dump([(BASE, 999, 5)], 0.0, 1.0)
        self.assertIn("999", text)


class CliTests(unittest.TestCase):
    def run_main(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = pr.main(argv)
        return rc, buf.getvalue()

    def test_report_from_a_file_and_labels(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "t.bin")
            with open(path, "wb") as f:
                f.write(pack(grid_trace(MIX)) + b"\x00\x01")  # cut mid-entry
            rc, out = self.run_main([path, "--from-s", "0"])
        self.assertEqual(rc, 0)
        for label in ("VBlank period", "kSwapApplied", "fps", "absent"):
            self.assertIn(label, out)

    def test_dump_option(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "t.bin")
            with open(path, "wb") as f:
                f.write(pack(grid_trace(MIX)))
            rc, out = self.run_main([path, "--dump-s", "0.1", "--dump-len", "0.1"])
        self.assertEqual(rc, 0)
        self.assertIn("kVBlank", out)

    def test_missing_file(self):
        rc, _ = self.run_main(["no-such-trace-file.bin"])
        self.assertNotEqual(rc, 0)


# ---- the GPU's timeline (0067) ------------------------------------------------------------------------------------------

GPU_SUBMIT, SUBMIT_US, GPU_BEGIN, GPU_END, PACE_IN, PACE_OUT = 64, 65, 66, 67, 68, 69
PRESENT_SUBMIT, PRESENT_WAIT, PQ_IN, PQ_HELD, PQ_OUT, FENCE_SUBMIT, BEGIN_SUBMIT, END_SUBMIT = 70, 71, 72, 73, 74, 75, 76, 77
MS = 1_000_000


def ms(x):
    return BASE + int(round(x * MS))


def screen(seq, submit, begin, end, us=100, carry=True):
    """The marks of one renderer screen: its submission (the time the call returned and how long it took, us) and its GPU begin
    and end (times in ms since BASE). With `carry`, the marks that name the submission that carried each."""
    e = [(ms(submit), GPU_SUBMIT, seq), (ms(submit), SUBMIT_US, us), (ms(begin), GPU_BEGIN, seq), (ms(end), GPU_END, seq)]
    if carry:
        e += [(ms(begin), BEGIN_SUBMIT, seq), (ms(end), END_SUBMIT, seq)]
    return e


def gpu_scenario(carry=True):
    """Four screens: the GPU idle 2.0 ms between A and B (B was submitted before A ended: a stall), 2.3 ms between B and C (C was
    submitted when the GPU was idle and began 0.3 ms after) and 6.0 ms between C and D (D was submitted during the gap and began 3 ms
    after). Game frames at 0, 20 and 40 ms."""
    e = []
    e += screen(1, 0.0, 0.2, 10.0, carry=carry)
    e += screen(2, 9.0, 12.0, 18.0, carry=carry)
    e += screen(3, 20.0, 20.3, 30.0, carry=carry)
    e += screen(4, 33.0, 36.0, 40.0, carry=carry)
    e += [(ms(t), SWAP_APPLIED, 0) for t in (0.0, 20.0, 40.0)]
    return sorted(e, key=lambda x: x[0])


class GpuAbsentTests(unittest.TestCase):
    def test_an_old_trace_has_no_gpu_section_and_the_same_absent_list(self):
        r = pr.analyze(grid_trace(MIX), from_s=0.0)
        self.assertIsNone(r["gpu"])
        text = pr.format_report(r)
        self.assertNotIn("THE GPU'S TIMELINE", text)
        self.assertNotIn("kGpu", text)
        self.assertNotIn("kPace", text)
        # the absent list is the one of the 63 kinds of before
        line = [x for x in text.splitlines() if x.startswith("  kinds absent from the file:")][0]
        listed = line.split(": ", 1)[1].split(", ")
        self.assertEqual(len(listed), len(set(listed)))
        self.assertTrue(all(pr.K[n] <= 63 for n in listed))
        self.assertIn("kGuestSleepFrom", listed)

    def test_the_sections_are_the_five_of_before(self):
        text = pr.format_report(pr.analyze(grid_trace(MIX), from_s=0.0))
        heads = [x[:2] for x in text.splitlines() if len(x) > 2 and x[0].isdigit() and x[1] == "."]
        self.assertEqual(heads, ["1.", "2.", "3.", "4.", "5."])

    def test_a_trace_with_the_new_kinds_lists_them_in_its_counts(self):
        text = pr.format_report(pr.analyze(grid_trace(MIX, extras=screen(1, 1.0, 1.5, 3.0)), from_s=0.0))
        self.assertIn("kGpuBegin", text)
        self.assertIn("THE GPU'S TIMELINE", text)


class GpuBusyAndGapsTests(unittest.TestCase):
    def setUp(self):
        self.r = pr.analyze(gpu_scenario(), from_s=0.0)
        self.g = self.r["gpu"]

    def test_screens_busy_time_and_its_share(self):
        self.assertEqual(self.g["screens"], 4)
        self.assertEqual(self.g["unpaired"], 0)
        # 9.8 + 6.0 + 9.7 + 4.0 ms of the 40 ms window
        self.assertAlmostEqual(self.g["busy_us"], 29500.0, places=0)
        self.assertAlmostEqual(self.g["busy_pct"], 100.0 * 29.5 / 40.0, places=1)

    def test_overlapping_screens_are_one_busy_interval(self):
        e = screen(1, 0.0, 1.0, 5.0) + screen(2, 0.5, 4.0, 9.0) + [(ms(0), SWAP_APPLIED, 0), (ms(10), SWAP_APPLIED, 0)]
        g = pr.analyze(sorted(e), from_s=0.0)["gpu"]
        self.assertAlmostEqual(g["busy_us"], 8000.0, places=0)  # 1..9 ms, not 4 + 5
        self.assertEqual(g["gaps"]["n"], 0)

    def test_the_gaps_and_their_size_histogram(self):
        gaps = self.g["gaps"]
        self.assertEqual(gaps["n"], 3)
        self.assertAlmostEqual(gaps["total_us"], 10300.0, places=0)
        self.assertAlmostEqual(gaps["pct"], 100.0 * 10.3 / 40.0, places=1)
        hist = {label: (n, us) for label, n, us in gaps["hist"]}
        self.assertEqual(sum(n for n, _ in hist.values()), 3)
        self.assertEqual(hist["2-5 ms"][0], 2)
        self.assertEqual(hist["5-10 ms"][0], 1)
        self.assertAlmostEqual(hist["5-10 ms"][1], 6000.0, places=0)
        self.assertEqual(hist["< 0.1 ms"][0], 0)

    def test_idle_time_per_game_frame(self):
        pf = self.g["idle_per_frame"]
        self.assertEqual(pf["n"], 2)
        # frame 0..20 ms: 4.0 ms of gap (2.0 before B, and 2.0 of the 2.3 before C); 20..40: 0.3 + 6.0
        self.assertAlmostEqual(pf["p50"], 5150.0, places=0)
        self.assertAlmostEqual(pf["max"], 6300.0, places=0)

    def test_the_report_names_the_numbers(self):
        text = pr.format_report(self.r)
        self.assertIn("6. THE GPU'S TIMELINE", text)
        self.assertIn("idle gaps", text)
        self.assertIn("2-5 ms", text)


class GpuGapCauseTests(unittest.TestCase):
    def check(self, carry):
        c = pr.analyze(gpu_scenario(carry), from_s=0.0)["gpu"]["gaps"]["causes"]
        self.assertEqual(c["stalled"][0], 1)  # B was submitted before the gap began, and did not start for 2 ms
        self.assertAlmostEqual(c["stalled"][1], 2000.0, places=0)
        self.assertEqual(c["nothing_submitted"][0], 1)  # C: the GPU had nothing, and began within 0.5 ms of its submission
        self.assertAlmostEqual(c["nothing_submitted"][1], 2300.0, places=0)
        self.assertEqual(c["other"][0], 1)  # D: submitted during the gap but begun 3 ms later
        self.assertAlmostEqual(c["other"][1], 6000.0, places=0)

    def test_with_the_submission_each_begin_names(self):
        self.check(True)

    def test_without_them_by_the_times(self):
        self.check(False)

    def test_the_causes_say_what_they_are_in_the_report(self):
        text = pr.format_report(pr.analyze(gpu_scenario(), from_s=0.0))
        self.assertIn("nothing submitted yet", text)
        self.assertIn("already submitted, not started", text)
        self.assertIn("other", text)


class GpuSubmissionLatencyTests(unittest.TestCase):
    def test_from_the_call_that_returned_to_the_begin(self):
        lat = pr.analyze(gpu_scenario(), from_s=0.0)["gpu"]["latency"]
        self.assertEqual(lat["n"], 4)
        self.assertAlmostEqual(lat["p50_us"], 1650.0, places=0)  # 200, 300, 3000, 3000
        self.assertAlmostEqual(lat["max_us"], 3000.0, places=0)
        self.assertEqual(lat["before_submit"], 0)

    def test_a_begin_before_its_submission_began_is_counted_and_said(self):
        # the begin 2 ms before the call that carried it was even made: the conversion is off by more than that
        e = screen(1, 10.0, 7.0, 12.0, us=500) + [(ms(0), SWAP_APPLIED, 0), (ms(20), SWAP_APPLIED, 0)]
        r = pr.analyze(sorted(e), from_s=0.0)
        lat = r["gpu"]["latency"]
        self.assertEqual(lat["before_submit"], 1)
        self.assertAlmostEqual(lat["worst_before_us"], 2500.0, places=0)  # (the call began 0.5 ms before it returned)
        self.assertIn("BEFORE ITS SUBMISSION", pr.format_report(r))

    def test_submit_calls_and_their_time(self):
        s = pr.analyze(gpu_scenario(), from_s=0.0)["gpu"]["submits"]
        self.assertEqual(s["n"], 4)
        self.assertEqual(s["us"]["p50"], 100)


class GpuPaceTests(unittest.TestCase):
    def test_the_gpu_state_during_the_renderers_waits(self):
        e = gpu_scenario() + [
            (ms(10.5), PACE_IN, 2), (ms(11.5), PACE_OUT, 2),  # inside the gap before B: the GPU is idle
            (ms(22.0), PACE_IN, 3), (ms(25.0), PACE_OUT, 3),  # inside C: the GPU is busy
        ]
        r = pr.analyze(sorted(e), from_s=0.0)
        p = r["gpu"]["pace"]
        self.assertEqual(p["n"], 2)
        self.assertAlmostEqual(p["sum_us"], 4000.0, places=0)
        self.assertAlmostEqual(p["idle_us"], 1000.0, places=0)
        self.assertAlmostEqual(p["idle_pct"], 25.0, places=1)
        self.assertEqual(p["mostly_idle"], 1)
        self.assertIn("the GPU was idle for 25.0 % of it", pr.format_report(r))

    def test_the_awaited_submission_is_looked_up_by_its_value(self):
        e = gpu_scenario() + [(ms(10.5), PACE_IN, 2), (ms(11.5), PACE_OUT, 2)]
        p = pr.analyze(sorted(e), from_s=0.0)["gpu"]["pace"]
        # value 2 was submitted at 9.0 ms: the wait began 1.5 ms after it and ended 2.5 ms after it
        self.assertAlmostEqual(p["since_submit_in"]["p50_us"], 1500.0, places=0)
        self.assertAlmostEqual(p["since_submit_out"]["p50_us"], 2500.0, places=0)

    def test_an_unclosed_wait_is_not_counted(self):
        e = gpu_scenario() + [(ms(10.5), PACE_IN, 2)]
        self.assertEqual(pr.analyze(sorted(e), from_s=0.0)["gpu"]["pace"]["n"], 0)

    def test_no_waits_is_said(self):
        text = pr.format_report(pr.analyze(gpu_scenario(), from_s=0.0))
        self.assertIn("kPaceIn/kPaceOut: absent", text)


class GpuPresenterTests(unittest.TestCase):
    def test_the_presenters_submissions_waits_and_hold_of_the_queue(self):
        e = gpu_scenario() + [
            (ms(11.0), PRESENT_WAIT, 1), (ms(11.0), PRESENT_SUBMIT, 5),  # a composition, in the gap before B
            (ms(30.0), PQ_IN, 7), (ms(30.5), PQ_HELD, 7), (ms(33.5), PQ_OUT, 7),  # it holds the queue for 3 ms
        ]
        p = pr.analyze(sorted(e), from_s=0.0)["gpu"]["presenter"]
        self.assertEqual(p["submits"], 1)
        self.assertEqual(p["waits"], 1)
        self.assertEqual(p["hold"]["n"], 1)
        self.assertAlmostEqual(p["hold"]["p50_us"], 3000.0, places=0)
        self.assertAlmostEqual(p["lock_wait"]["p50_us"], 500.0, places=0)
        # the 3 ms hold lies inside the gap before D (30..36 ms), and the composition was submitted in the one before B
        self.assertEqual(p["gaps_with_submit"][0], 1)
        self.assertAlmostEqual(p["hold_in_gaps_us"], 3000.0, places=0)

    def test_no_presenter_marks_is_said(self):
        text = pr.format_report(pr.analyze(gpu_scenario(), from_s=0.0))
        self.assertIn("presenter: no kPresentSubmit", text)


class GpuWindowTests(unittest.TestCase):
    def test_gaps_and_busy_are_clipped_to_the_window(self):
        r = pr.analyze(gpu_scenario(), from_s=0.011, to_s=0.025)  # 11..25 ms
        g = r["gpu"]
        # busy: B 12..18 = 6.0, C 20.3..25 = 4.7; gaps: 11..12 (1.0 of the 2.0), 18..20.3 (2.3)
        self.assertAlmostEqual(g["busy_us"], 10700.0, places=0)
        self.assertAlmostEqual(g["gaps"]["total_us"], 3300.0, places=0)
        self.assertEqual(g["gaps"]["n"], 2)

    def test_a_begin_with_no_end_is_unpaired(self):
        e = gpu_scenario() + [(ms(41.0), GPU_BEGIN, 99)]
        self.assertEqual(pr.analyze(sorted(e), from_s=0.0)["gpu"]["unpaired"], 1)


class GpuCliTests(unittest.TestCase):
    def test_the_report_of_a_file_and_the_dump_name_the_new_kinds(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "t.bin")
            with open(path, "wb") as f:
                f.write(pack(gpu_scenario()))
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = pr.main([path, "--from-s", "0"])
            self.assertEqual(rc, 0)
            self.assertIn("6. THE GPU'S TIMELINE", buf.getvalue())
            buf = io.StringIO()
            with redirect_stdout(buf):
                pr.main([path, "--dump-s", "0", "--dump-len", "0.05"])
            self.assertIn("kGpuBegin", buf.getvalue())
            self.assertIn("kGpuSubmit", buf.getvalue())


# ---- every submission's span on the GPU (0069) --------------------------------------------------------------------------

SEEN, SPAN_BEGIN, SPAN_END = 78, 79, 80


def submission(value, submit, seen, begin, end, us=100, presenter=False, span=True):
    """One submission to the queue: its kGpuSubmit (the time the call returned, `us` the call took), and with `span` its three GPU
    marks, all with its value (times in ms since BASE). `presenter`: the composition (also a kPresentSubmit)."""
    e = [(ms(submit), GPU_SUBMIT, value), (ms(submit), SUBMIT_US, us)]
    if presenter:
        e.append((ms(submit), PRESENT_SUBMIT, value))
    if span:
        e += [(ms(seen), SEEN, value), (ms(begin), SPAN_BEGIN, value), (ms(end), SPAN_END, value)]
    return e


def span_scenario():
    """Five submissions. R1 0.2..10.0 ms. R2 begins at 12.0 (submitted at 9.0, before the GPU went idle at 10.0; the GPU saw it at 9.5
    and it started 2.5 ms later: a wait at its start). P3, the presenter's composition, 20.3..30.0 (submitted at 19.0, in the gap that
    began at 18.0). R4 36.0..40.0 (submitted at 33.0, in the gap that began at 30.0). Submission 9 has no span. Game frames at 0, 20
    and 40 ms."""
    e = []
    e += submission(1, 0.0, 0.1, 0.2, 10.0)
    e += submission(2, 9.0, 9.5, 12.0, 18.0)
    e += submission(3, 19.0, 20.0, 20.3, 30.0, presenter=True)
    e += submission(4, 33.0, 33.1, 36.0, 40.0)
    e += submission(9, 36.5, 0, 0, 0, span=False)
    e += [(ms(t), SWAP_APPLIED, 0) for t in (0.0, 20.0, 40.0)]
    return sorted(e, key=lambda x: x[0])


class SpanAbsentTests(unittest.TestCase):
    def test_a_trace_without_the_new_kinds_has_no_section_7_and_does_not_list_them_as_absent(self):
        for entries in (grid_trace(MIX), gpu_scenario()):
            r = pr.analyze(entries, from_s=0.0)
            self.assertIsNone(r["spans"])
            text = pr.format_report(r)
            self.assertNotIn("EVERY SUBMISSION", text)
            self.assertNotIn("kSubmitGpu", text)
            heads = [x[:2] for x in text.splitlines() if len(x) > 2 and x[0].isdigit() and x[1] == "."]
            self.assertEqual(heads, ["1.", "2.", "3.", "4.", "5."] + (["6."] if r["gpu"] is not None else []))

    def test_a_trace_with_them_has_section_7_and_names_the_kinds(self):
        r = pr.analyze(span_scenario(), from_s=0.0)
        self.assertIsNotNone(r["spans"])
        text = pr.format_report(r)
        self.assertIn("7. EVERY SUBMISSION ON THE GPU", text)
        self.assertIn("kSubmitGpuBegin", text)
        self.assertNotIn("kinds absent from the file: none", text)  # (it lists the 60-odd kinds this trace has none of)
        line = [x for x in text.splitlines() if x.startswith("  kinds absent from the file:")][0]
        self.assertNotIn("kSubmitGpu", line)

    def test_the_kinds_are_the_three_after_77(self):
        self.assertEqual([pr.K[n] for n in ("kSubmitGpuSeen", "kSubmitGpuBegin", "kSubmitGpuEnd")], [78, 79, 80])
        self.assertEqual(pr.K["kGpuEndSubmit"], 77)


class SpanBusyAndGapsTests(unittest.TestCase):
    def setUp(self):
        self.r = pr.analyze(span_scenario(), from_s=0.0)
        self.s = self.r["spans"]

    def test_every_submission_and_the_ones_without_a_span(self):
        sb = self.s["submits"]
        self.assertEqual(sb["n"], 5)
        self.assertEqual(sb["with_span"], 4)
        self.assertEqual(sb["without_span"], 1)
        self.assertEqual(sb["unpaired"], 0)

    def test_the_union_of_the_spans_is_the_gpu_busy_share(self):
        # 9.8 + 6.0 + 9.7 + 4.0 ms of the 40 ms window
        self.assertAlmostEqual(self.s["busy_us"], 29500.0, places=0)
        self.assertAlmostEqual(self.s["busy_pct"], 100.0 * 29.5 / 40.0, places=1)

    def test_overlapping_spans_are_counted_once(self):
        e = submission(1, 0.0, 0.0, 1.0, 5.0) + submission(2, 0.5, 0.5, 4.0, 9.0) + [(ms(0), SWAP_APPLIED, 0), (ms(10), SWAP_APPLIED, 0)]
        s = pr.analyze(sorted(e), from_s=0.0)["spans"]
        self.assertAlmostEqual(s["busy_us"], 8000.0, places=0)  # 1..9 ms, not 4 + 5
        self.assertEqual(s["gaps"]["n"], 0)

    def test_the_gaps_their_histogram_and_the_idle_time_per_game_frame(self):
        g = self.s["gaps"]
        self.assertEqual(g["n"], 3)
        self.assertAlmostEqual(g["total_us"], 10300.0, places=0)
        hist = {label: (n, us) for label, n, us in g["hist"]}
        self.assertEqual(hist["2-5 ms"][0], 2)
        self.assertEqual(hist["5-10 ms"][0], 1)
        self.assertEqual(sum(n for n, _ in hist.values()), 3)
        pf = g["per_frame"]
        self.assertEqual(pf["n"], 2)
        self.assertAlmostEqual(pf["p50"], 5150.0, places=0)  # 4.0 ms in the first frame, 6.3 in the second
        self.assertAlmostEqual(pf["max"], 6300.0, places=0)

    def test_each_gap_by_the_submission_that_ended_it(self):
        e = self.s["enders"]
        # R2 had been submitted (its call began at 8.9 ms) before the gap began at 10.0: it waited, and its wait is the gap
        self.assertEqual(e["waited"][0], 1)
        self.assertAlmostEqual(e["waited"][1], 2000.0, places=0)
        self.assertAlmostEqual(e["held_us"], 2000.0, places=0)  # the gap lies inside its seen (9.5) .. begin (12.0)
        # P3 (call began 18.9, after the gap began at 18.0) and R4 (32.9, after 30.0): the GPU had nothing to run
        self.assertEqual(e["not_waited"][0], 2)
        self.assertAlmostEqual(e["not_waited"][1], 8300.0, places=0)
        self.assertEqual(e["unknown"][0], 0)
        # the owner of the submission that ended each gap
        self.assertEqual(e["by_presenter"][0], 1)
        self.assertAlmostEqual(e["by_presenter"][1], 2300.0, places=0)
        self.assertEqual(e["by_renderer"][0], 2)
        self.assertAlmostEqual(e["by_renderer"][1], 8000.0, places=0)

    def test_a_gap_whose_ender_has_no_submit_mark_is_unknown(self):
        e = [x for x in span_scenario() if not (x[1] in (GPU_SUBMIT, SUBMIT_US) and x[2] == 2)]
        en = pr.analyze(e, from_s=0.0)["spans"]["enders"]
        self.assertEqual(en["unknown"][0], 1)
        self.assertEqual(en["waited"][0], 0)

    def test_the_time_of_the_spans_by_owner(self):
        o = self.s["owners"]
        self.assertAlmostEqual(o["presenter_us"], 9700.0, places=0)
        self.assertAlmostEqual(o["renderer_us"], 19800.0, places=0)
        self.assertAlmostEqual(o["presenter_pct"], 100.0 * 9.7 / 40.0, places=1)
        self.assertAlmostEqual(o["renderer_pct"], 100.0 * 19.8 / 40.0, places=1)

    def test_the_presenters_composition_per_game_frame_and_per_submission(self):
        p = self.s["presenter"]
        self.assertEqual(p["spans"]["n"], 1)
        self.assertAlmostEqual(p["spans"]["p50"], 9700.0, places=0)
        self.assertEqual(p["per_frame"]["n"], 2)
        self.assertAlmostEqual(p["per_frame"]["p50"], 4850.0, places=0)  # 0 ms in the first frame, 9.7 in the second
        self.assertAlmostEqual(p["per_frame"]["p95"], 9700.0, places=0)

    def test_the_wait_at_the_start_of_each_submission(self):
        w = self.s["start_wait"]
        # begin - seen: R1 0.1, R2 2.5, P3 0.3, R4 2.9
        self.assertEqual(w["renderer"]["n"], 3)
        self.assertAlmostEqual(w["renderer"]["max"], 2900.0, places=0)
        self.assertEqual(w["presenter"]["n"], 1)
        self.assertAlmostEqual(w["presenter"]["p50"], 300.0, places=0)

    def test_the_report_names_the_numbers(self):
        text = pr.format_report(self.r)
        self.assertIn("7. EVERY SUBMISSION ON THE GPU", text)
        self.assertIn("GPU busy by the union of the submissions' spans", text)
        self.assertIn("already submitted before the gap began", text)
        self.assertIn("presenter's composition", text)
        self.assertIn("2-5 ms", text)


class SpanWindowTests(unittest.TestCase):
    def test_spans_and_gaps_are_clipped_to_the_window(self):
        s = pr.analyze(span_scenario(), from_s=0.011, to_s=0.025)["spans"]  # 11..25 ms
        # busy: R2 12..18 = 6.0, P3 20.3..25 = 4.7; gaps: 11..12 (1.0 of the 2.0), 18..20.3 (2.3)
        self.assertAlmostEqual(s["busy_us"], 10700.0, places=0)
        self.assertAlmostEqual(s["gaps"]["total_us"], 3300.0, places=0)
        self.assertEqual(s["gaps"]["n"], 2)
        self.assertAlmostEqual(s["owners"]["presenter_us"], 4700.0, places=0)

    def test_a_begin_with_no_end_is_unpaired_and_a_value_is_paired_by_its_own(self):
        e = span_scenario() + [(ms(41.0), SPAN_BEGIN, 77), (ms(2.0), SPAN_END, 55)]
        s = pr.analyze(sorted(e), from_s=0.0)["spans"]
        self.assertEqual(s["submits"]["unpaired"], 2)
        self.assertAlmostEqual(s["busy_us"], 29500.0, places=0)


class SpanScreenCheckTests(unittest.TestCase):
    def test_a_screen_begins_inside_the_span_of_the_submission_its_mark_names(self):
        # screen 7 began at 5 ms, carried by submission 1 (span 0.2..10); screen 8 began at 25 ms and its mark names submission 2 (span
        # 12..18) -- a wrong pairing
        e = span_scenario() + [(ms(5.0), GPU_BEGIN, 7), (ms(8.0), GPU_END, 7), (ms(5.0), BEGIN_SUBMIT, 1), (ms(8.0), END_SUBMIT, 1),
                               (ms(25.0), GPU_BEGIN, 8), (ms(26.0), GPU_END, 8), (ms(25.0), BEGIN_SUBMIT, 2), (ms(26.0), END_SUBMIT, 2)]
        c = pr.analyze(sorted(e), from_s=0.0)["spans"]["screen_check"]
        self.assertEqual(c["n"], 2)
        self.assertEqual(c["inside"], 1)
        self.assertEqual(c["end_inside"], 1)
        text = pr.format_report(pr.analyze(sorted(e), from_s=0.0))
        self.assertIn("screens whose begin lies inside the span of the submission", text)

    def test_no_screens_is_said(self):
        text = pr.format_report(pr.analyze(span_scenario(), from_s=0.0))
        self.assertIn("screens with a begin and its carrier's span: none", text)


class SpanCliTests(unittest.TestCase):
    def test_the_report_of_a_file_and_the_dump_name_the_new_kinds(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "t.bin")
            with open(path, "wb") as f:
                f.write(pack(span_scenario()))
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = pr.main([path, "--from-s", "0"])
            self.assertEqual(rc, 0)
            self.assertIn("7. EVERY SUBMISSION ON THE GPU", buf.getvalue())
            buf = io.StringIO()
            with redirect_stdout(buf):
                pr.main([path, "--dump-s", "0", "--dump-len", "0.05"])
            self.assertIn("kSubmitGpuBegin", buf.getvalue())
            self.assertIn("kSubmitGpuSeen", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
