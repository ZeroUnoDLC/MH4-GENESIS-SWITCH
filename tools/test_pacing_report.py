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


if __name__ == "__main__":
    unittest.main()
