#!/usr/bin/env python3
"""Reader for 4u-native's pacing trace (MH4N_PACING_TRACE=<file>, mh4n/pacing_trace.h): who waits for whom, per frame.

    python -I tools/pacing_report.py TRACE [--from-s S] [--to-s S] [--dump-s S --dump-len S]

The file is a sequence of 16-byte little-endian records {u64 ns (CLOCK_MONOTONIC); u32 kind; u32 value}. A last
record cut in half (the process was killed while the trace's thread wrote) is ignored. Standard library only.

Times in the report are seconds since the FIRST mark. By default the window is the run after its first 60 %
(the load and the first scenes are skipped); --from-s and --to-s choose it. Counters and times are in us.
The trace has no thread id: the thread of each kind is the one of the source line that marks it (see THREADS).
"""
import argparse
import bisect
import math
import statistics
import struct
import sys

# the Kind enum of mh4n/pacing_trace.h
KINDS = {
    1: "kFrameStart", 2: "kLimiterIn", 3: "kLimiterOut", 4: "kVBlank", 5: "kSwapApplied", 6: "kPublish",
    7: "kAppPicture", 8: "kAppPresentIn", 9: "kAppPresentOut", 10: "kVsync", 11: "kVBlankAdjust", 12: "kSleep",
    13: "kRenderFrame", 14: "kRenderSync", 15: "kRenderTex", 16: "kRenderPace", 17: "kRenderDraw",
    18: "kRenderWriteback", 19: "kRenderRing", 20: "kRenderSkipped", 21: "kRenderCpu", 22: "kRenderMaterialize",
    23: "kRenderCompose", 24: "kRenderVertex", 25: "kRenderPrep", 26: "kRenderTarget", 27: "kRenderFallback",
    28: "kRenderAsyncBuilds", 29: "kRenderUploads", 30: "kRenderGpu", 31: "kQueueWait", 32: "kAppPresentSlot",
    33: "kRenderDecode", 34: "kRenderUpload", 35: "kRenderLoad", 36: "kRenderCreate", 37: "kRenderWbCpu",
    38: "kRenderWbTexture", 39: "kRenderWbGx", 40: "kRenderWbOverlap", 41: "kRenderWbOther", 42: "kAppInput",
    43: "kInputSet", 44: "kInputLatch", 45: "kInputSample", 46: "kPadRead", 47: "kGxCommand", 48: "kPublishSwap",
    49: "kSwapCount", 50: "kAppShown", 51: "kAppMargin", 52: "kAppPhase", 53: "kRenderAbPhase", 54: "kAppTopGpu",
    55: "kTargetHandOver", 56: "kSharedFence", 57: "kAppPending", 58: "kGspInterrupt", 59: "kRenderListIn",
    60: "kRenderListOut", 61: "kGuestIdle", 62: "kGuestSleep", 63: "kGuestSleepFrom",
}
K = {name: num for num, name in KINDS.items()}

_EMU = "emulator thread (guest code, kernel, VBlank event)"
_REN = "renderer thread"
_APP = "4u-native's app (not in our runner)"
# which thread marks each kind, read from the marking source lines (hooks.cpp, scheduler.cpp, gsp/state.cpp,
# queue_gpu.cpp, display_mem.cpp, native_gpu.cpp, svc.cpp, live_input.cpp)
THREADS = {
    "kFrameStart": _EMU, "kLimiterIn": _EMU, "kLimiterOut": _EMU, "kSleep": _EMU, "kPadRead": _EMU,
    "kVBlank": _EMU, "kVBlankAdjust": _EMU, "kSwapApplied": _EMU, "kSwapCount": _EMU, "kGxCommand": _EMU,
    "kGspInterrupt": _EMU, "kGuestIdle": _EMU, "kGuestSleep": _EMU, "kGuestSleepFrom": _EMU,
    "kQueueWait": _EMU + ": the thread that waits for the renderer's queue", "kInputSample": _EMU,
    "kInputLatch": "app's input thread or " + _EMU, "kInputSet": _APP,
    "kPublish": _REN, "kPublishSwap": _REN, "kRenderListIn": _REN, "kRenderListOut": _REN, "kRenderFrame": _REN,
    "kSharedFence": _REN, "kTargetHandOver": _REN,
}
for _n in KINDS.values():
    if _n.startswith("kRender") and _n not in ("kRenderListIn", "kRenderListOut"):
        THREADS[_n] = _REN + " (counter, marked at its top-screen VBlank)"
    elif _n.startswith("kApp") or _n == "kVsync":
        THREADS[_n] = _APP

VBLANK_FALLBACK_US = 16666.7
RENDER_KINDS = (("frame", "kRenderFrame"), ("pace", "kRenderPace"), ("gpu", "kRenderGpu"))


def parse_trace(data):
    """The marks of a trace file as (ns, kind, value) tuples sorted by time. A cut last record and the records
    never filled in (ns 0) are dropped."""
    usable = len(data) - len(data) % 16
    out = [e for e in struct.iter_unpack("<QII", data[:usable]) if e[0] != 0]
    out.sort(key=lambda e: e[0])
    return out


def _pct(sorted_values, p):
    """Nearest-rank percentile of an already sorted list."""
    if not sorted_values:
        return None
    return sorted_values[max(0, math.ceil(p / 100.0 * len(sorted_values)) - 1)]


def _stats(values, suffix=""):
    v = sorted(values)
    s = {"n": len(v), "p50" + suffix: None, "p95" + suffix: None, "max" + suffix: None, "sum" + suffix: 0,
         "mean" + suffix: None}
    if v:
        s["p50" + suffix] = statistics.median(v)
        s["p95" + suffix] = _pct(v, 95)
        s["max" + suffix] = v[-1]
        s["sum" + suffix] = sum(v)
        s["mean" + suffix] = sum(v) / len(v)
    return s


def _pairs(marks, open_pred, close_pred):
    """Durations (us) of in/out pairs in a time-ordered list of (ns, value, kind)."""
    out, start = [], None
    for ns, value, kind in marks:
        if open_pred(kind, value):
            start = ns
        elif close_pred(kind, value) and start is not None:
            out.append((ns - start) / 1000.0)
            start = None
    return out


DEFAULT_FROM_FRAME = 2400  # the village window of the project's other analyses (tools/s7_console_summary.sh --from 2400)


def analyze(entries, from_s=None, to_s=None, from_frame=None, to_frame=None):
    """The numbers of the report, over a window of the run (seconds since the first mark).

    The window is, in order: from_s/to_s if given; else the first kFrameStart whose value >= from_frame (default
    DEFAULT_FROM_FRAME) to the last one <= to_frame (default the end); else, when no kFrameStart reaches
    from_frame, the run after its first 60 %."""
    if not entries:
        return {"empty": True}
    t0 = entries[0][0]
    run_s = (entries[-1][0] - t0) / 1e9
    frames = [(ns, v) for ns, kind, v in entries if kind == K["kFrameStart"]]
    explicit_frames = from_frame is not None or to_frame is not None
    f_lo = DEFAULT_FROM_FRAME if from_frame is None else from_frame
    first = next((ns for ns, v in frames if v >= f_lo), None)
    last = None
    if first is not None:
        last = next((ns for ns, v in reversed(frames) if ns >= first and (to_frame is None or v <= to_frame)), None)
    if from_s is not None or to_s is not None:
        basis = "seconds"
    elif first is not None and last is not None:
        basis = "frames"
    else:
        basis = "time fraction"
    if from_s is not None:
        lo_s = from_s
    elif basis == "frames":
        lo_s = (first - t0) / 1e9
    else:
        lo_s = 0.6 * run_s
    if to_s is not None:
        hi_s = min(to_s, run_s)
    elif basis == "frames" and to_frame is not None:
        hi_s = (last - t0) / 1e9
    else:
        hi_s = run_s
    lo, hi = t0 + round(lo_s * 1e9), t0 + round(hi_s * 1e9)
    width_s = max(hi_s - lo_s, 1e-9)
    width_us = width_s * 1e6
    win = [e for e in entries if lo <= e[0] <= hi]
    in_win = [v for ns, v in frames if lo <= ns <= hi]
    r_window = {"from_frame": in_win[0] if in_win else None, "to_frame": in_win[-1] if in_win else None}
    by = {}
    for ns, kind, value in win:
        by.setdefault(kind, []).append((ns, value))
    counts_all = {}
    for _, kind, _ in entries:
        counts_all[kind] = counts_all.get(kind, 0) + 1
    r = {
        "empty": False,
        "total": len(entries),
        "window": {"from_s": lo_s, "to_s": hi_s, "run_s": run_s, "width_s": width_s, "basis": basis,
                   "asked_frames": explicit_frames},
        "counts": {k: len(v) for k, v in by.items()},
        "counts_all": counts_all,
    }

    r["window"].update(r_window)

    # the VBlank grid
    vts = [ns for ns, _ in by.get(K["kVBlank"], [])]
    iv = [(b - a) / 1000.0 for a, b in zip(vts, vts[1:])]
    vb = {"n": len(vts), "period_us": None, "mean_period_us": None, "jitter_us": None, "p95_dev_us": None,
          "gaps": 0}
    if iv:
        med = statistics.median(iv)
        regular = [x for x in iv if 0.5 * med <= x <= 1.5 * med]
        vb["period_us"] = med
        vb["gaps"] = sum(1 for x in iv if x > 1.5 * med)
        vb["mean_period_us"] = sum(regular) / len(regular) if regular else None
        if len(regular) > 1:
            vb["jitter_us"] = statistics.pstdev(regular)
        if regular:
            vb["p95_dev_us"] = _pct(sorted(abs(x - med) for x in regular), 95)
    r["vblank"] = vb
    period_us = vb["period_us"] or VBLANK_FALLBACK_US

    # the game's frames on the grid
    src = None
    for name in ("kSwapApplied", "kFrameStart"):
        if len(by.get(K[name], [])) >= 2:
            src = name
            break
    fr = {"source": src, "n": 0, "hist": {0: 0, 1: 0, 2: 0, 3: 0, 4: 0}, "fps": None, "mean_vblanks": None,
          "pct_2_or_3": None, "by_vblanks": {}}
    if src:
        ft = [ns for ns, _ in by[K[src]]]
        ks = []
        for a, b in zip(ft, ft[1:]):
            if vts:
                ks.append(bisect.bisect_right(vts, b) - bisect.bisect_right(vts, a))
            else:
                ks.append(int(round((b - a) / 1000.0 / period_us)))
        fr["n"] = len(ks)
        for k in ks:
            fr["hist"][min(k, 4)] += 1
        span = (ft[-1] - ft[0]) / 1e9
        fr["fps"] = len(ks) / span if span > 0 else None
        fr["mean_vblanks"] = sum(ks) / len(ks)
        fr["pct_2_or_3"] = 100.0 * (fr["hist"][2] + fr["hist"][3]) / len(ks)
        # per length of frame: what the other threads did inside it (a mark belongs to the frame whose
        # interval, (previous frame mark, this one], it falls in)
        acc = {}
        for i, k in enumerate(ks):
            acc.setdefault(min(k, 4), []).append(i)
        sums = {b: {"queue_wait_us": 0.0, "render_busy_us": 0.0, "pace_us": 0.0, "gpu_us": 0.0} for b in acc}
        bucket_of = {i: min(k, 4) for i, k in enumerate(ks)}
        per_frame = {key: [0.0] * len(ks) for key in sums[next(iter(sums))]} if sums else {}
        for kind_name, key in (("kQueueWait", "queue_wait_us"), ("kRenderFrame", "render_busy_us"),
                               ("kRenderPace", "pace_us"), ("kRenderGpu", "gpu_us")):
            for ns, value in by.get(K[kind_name], []):
                j = bisect.bisect_left(ft, ns)
                if 1 <= j <= len(ks):
                    sums[bucket_of[j - 1]][key] += value
                    per_frame[key][j - 1] += value
        for b, idx in acc.items():
            fr["by_vblanks"][b] = {"n": len(idx)}
            for key, total in sums[b].items():
                fr["by_vblanks"][b][key] = total / len(idx)
        # the same sums for each frame, as distributions (the renderer's marks are per VBlank item, not per game frame)
        fr["per_frame"] = {key: _stats(vals) for key, vals in per_frame.items()}
        for b in (1, 2, 3, 4):
            fr["by_vblanks"].setdefault(b, {"n": 0, "queue_wait_us": 0.0, "render_busy_us": 0.0,
                                            "pace_us": 0.0, "gpu_us": 0.0})
    r["frames"] = fr

    # the renderer
    rd = {}
    for key, name in RENDER_KINDS:
        rd[key] = _stats([v for _, v in by.get(K[name], [])])
    rd["frame_busy_pct"] = 100.0 * rd["frame"]["sum"] / width_us
    rd["gpu_busy_pct"] = 100.0 * rd["gpu"]["sum"] / width_us
    rd["pace_pct"] = 100.0 * rd["pace"]["sum"] / width_us
    r["render"] = rd

    # the publication of a screen against the swap it shows
    swaps = by.get(K["kSwapCount"], [])
    pubs = by.get(K["kPublishSwap"], [])
    lat, coalesced, unpub, j = [], 0, 0, 0
    for sns, k in swaps:
        while j < len(pubs) and pubs[j][1] < k:
            j += 1
        if j >= len(pubs):
            unpub += 1
            continue
        lat.append(max(0.0, (pubs[j][0] - sns) / 1000.0))
        if pubs[j][1] > k:
            coalesced += 1
    pb = _stats(lat, "_us")
    pb["n"] = len(lat)
    pb["period_us"] = period_us
    pb["missed"] = sum(1 for x in lat if x > period_us)
    pb["missed_pct"] = 100.0 * pb["missed"] / len(lat) if lat else None
    pb["unpublished"] = unpub
    pb["coalesced"] = coalesced
    offs = []
    for ns, _ in by.get(K["kPublish"], []):
        i = bisect.bisect_right(vts, ns) - 1
        if i >= 0:
            offs.append((ns - vts[i]) / 1000.0)
    pb["since_vblank"] = _stats(offs, "_us")
    r["publish"] = pb

    # the GX lists the renderer records
    seq = sorted([(ns, v, K["kRenderListIn"]) for ns, v in by.get(K["kRenderListIn"], [])] +
                 [(ns, v, K["kRenderListOut"]) for ns, v in by.get(K["kRenderListOut"], [])], key=lambda x: x[0])
    durs = _pairs(seq, lambda k, v: k == K["kRenderListIn"], lambda k, v: k == K["kRenderListOut"])
    li = _stats(durs, "_us")
    li["draws_sum"] = sum(v for _, v in by.get(K["kRenderListOut"], []))
    li["words_sum"] = sum(v for _, v in by.get(K["kRenderListIn"], []))
    li["us_per_s"] = li["sum_us"] / width_s
    li["us_per_frame"] = li["sum_us"] / fr["n"] if fr["n"] else None
    r["lists"] = li

    # the game's thread
    qw = _stats([v for _, v in by.get(K["kQueueWait"], [])], "_us")
    qw["us_per_s"] = qw["sum_us"] / width_s
    qw["us_per_frame"] = qw["sum_us"] / fr["n"] if fr["n"] else None
    seq = [(ns, v, K["kGuestIdle"]) for ns, v in by.get(K["kGuestIdle"], [])]
    idle = _stats(_pairs(seq, lambda k, v: v == 1, lambda k, v: v == 0), "_us")
    idle["pct"] = 100.0 * idle["sum_us"] / width_us
    seq = sorted([(ns, v, K["kLimiterIn"]) for ns, v in by.get(K["kLimiterIn"], [])] +
                 [(ns, v, K["kLimiterOut"]) for ns, v in by.get(K["kLimiterOut"], [])], key=lambda x: x[0])
    lim = _stats(_pairs(seq, lambda k, v: k == K["kLimiterIn"], lambda k, v: k == K["kLimiterOut"]), "_us")
    lim["sleep_n"] = len(by.get(K["kSleep"], []))
    lim["sleep_sum_us"] = sum(v for _, v in by.get(K["kSleep"], []))
    r["game"] = {"queue_wait": qw, "idle": idle, "limiter": lim}
    return r


def _f(x, digits=0):
    return "-" if x is None else f"{x:.{digits}f}"


def _kind_name(kind):
    return KINDS.get(kind, f"kind#{kind}")


def _stat_line(label, s, suffix, unit="us"):
    if s["n"] == 0:
        return f"  {label}: absent (no mark in the window)"
    return (f"  {label}: n={s['n']}  p50={_f(s['p50' + suffix], 0)} {unit}  p95={_f(s['p95' + suffix], 0)} {unit}"
            f"  max={_f(s['max' + suffix], 0)} {unit}  sum={_f(s['sum' + suffix], 0)} {unit}")


def format_report(r):
    """The result of analyze() as text (ASCII)."""
    if r.get("empty"):
        return "The trace is empty: no complete mark in the file.\n"
    w = r["window"]
    L = []
    L.append("PACING TRACE REPORT (times in seconds since the first mark; values in us unless said)")
    L.append(f"{r['total']} marks in the file ({r['total'] * 16 / 1048576:.1f} MB)")
    if r["total"] >= 65536 and r["total"] % 65536 == 0:
        L.append("WARNING: BUFFER FULL? The count is a whole multiple of 64 Ki marks, as when the buffer (MH4N_PACING_TRACE_MB, "
                 "16 MB = 1 Mi marks) ran out: the marks after that were dropped, so the end of the run is missing. "
                 "Raise MH4N_PACING_TRACE_MB.")
    fr_txt = (f"game frames {w['from_frame']} .. {w['to_frame']} (kFrameStart)" if w["from_frame"] is not None
              else "no kFrameStart in it")
    why = {"frames": f"chosen by game frame (from {w['from_frame']} unless --from-frame says otherwise)",
           "seconds": "chosen by --from-s/--to-s",
           "time fraction": f"time fraction: no kFrameStart reached game frame {DEFAULT_FROM_FRAME}, so the run after its first 60 %"}[w["basis"]]
    L.append(f"run: {w['run_s']:.3f} s. window: {w['from_s']:.3f} .. {w['to_s']:.3f} s ({w['width_s']:.3f} s), {fr_txt}")
    L.append(f"window basis: {why}")
    L.append("")
    L.append("1. MARKS PER KIND (window / whole file; the thread is the one of the marking source line)")
    for kind in sorted(r["counts_all"]):
        name = _kind_name(kind)
        L.append(f"  {name:<20} {r['counts'].get(kind, 0):>8} / {r['counts_all'][kind]:<8} {THREADS.get(name, '?')}")
    present = {_kind_name(k) for k in r["counts_all"]}
    absent = [n for n in KINDS.values() if n not in present]
    L.append("  kinds absent from the file: " + (", ".join(absent) if absent else "none"))
    L.append("")
    v = r["vblank"]
    L.append("2. THE VBLANK GRID (kVBlank, the emulated VBlank)")
    if v["n"] < 2:
        L.append("  absent or a single mark: no grid")
    else:
        L.append(f"  VBlank period: p50 {_f(v['period_us'], 1)} us ({1e6 / v['period_us']:.2f} Hz), "
                 f"mean of the regular ones {_f(v['mean_period_us'], 1)} us, n={v['n']}")
        L.append(f"  jitter: stdev {_f(v['jitter_us'], 1)} us, p95 deviation from the period {_f(v['p95_dev_us'], 1)} us; "
                 f"gaps over 1.5 periods: {v['gaps']}")
    L.append("")
    f = r["frames"]
    L.append("3. THE GAME'S FRAMES ON THE GRID (the VBlanks between two consecutive frame marks)")
    if not f["source"]:
        L.append("  absent: fewer than 2 kSwapApplied and fewer than 2 kFrameStart in the window")
    else:
        extra = "a VBlank that latched a new top-screen buffer" if f["source"] == "kSwapApplied" \
            else "the game's main loop starting a frame"
        L.append(f"  frame mark used: {f['source']} ({extra}); intervals: {f['n']}")
        L.append("  VBlanks per frame:  " + "   ".join(
            f"{('4+' if b == 4 else str(b))}: {f['hist'][b]} ({100.0 * f['hist'][b] / f['n']:.1f} %)"
            for b in (1, 2, 3, 4)) + (f"   0: {f['hist'][0]}" if f["hist"][0] else ""))
        L.append(f"  mean {f['mean_vblanks']:.3f} VBlanks per frame; fps (frames / time between the first and last mark): "
                 f"{_f(f['fps'], 2)} fps")
        L.append(f"  frames of exactly 2 or 3 VBlanks: {f['pct_2_or_3']:.1f} % (the 2-or-3 hypothesis holds if this is near 100)")
        L.append("  per frame length, mean per frame of what fell inside it (attribution by time; the renderer's marks "
                 "of a frame are not the same frame's):")
        L.append("    VBlanks   frames   queue wait   renderer busy   renderer pace   gpu")
        for b in (1, 2, 3, 4):
            e = f["by_vblanks"][b]
            L.append(f"    {('4+' if b == 4 else b)!s:>7} {e['n']:>8} {e['queue_wait_us']:>12.0f} {e['render_busy_us']:>15.0f} "
                     f"{e['pace_us']:>15.0f} {e['gpu_us']:>5.0f}   (us)")
        pf = f["per_frame"]
        L.append("  per game frame, the sum of the marks that fell inside it (p50 / p95, us):")
        for key, label in (("render_busy_us", "renderer busy (kRenderFrame)"), ("pace_us", "renderer waited for the GPU (kRenderPace)"),
                           ("gpu_us", "GPU time (kRenderGpu)"), ("queue_wait_us", "game thread waited for the queue (kQueueWait)")):
            L.append(f"    {label:<46} {_f(pf[key]['p50'])} / {_f(pf[key]['p95'])}")
    L.append("")
    d = r["render"]
    L.append("4. THE RENDERER (marks per VBlank item the renderer thread runs, not per game frame; a zero counter is not marked)")
    L.append(_stat_line("kRenderFrame (busy CPU of the renderer thread, a frame)", d["frame"], ""))
    L.append(_stat_line("kRenderPace (waited for the GPU)", d["pace"], ""))
    L.append(_stat_line("kRenderGpu (GPU time of the screens finished since the last mark)", d["gpu"], ""))
    if d["frame"]["n"]:
        L.append(f"  renderer busy {d['frame_busy_pct']:.1f} % of the window, waiting for the GPU {d['pace_pct']:.1f} %, "
                 f"GPU busy {d['gpu_busy_pct']:.1f} %")
    elif d["gpu"]["n"]:
        L.append(f"  GPU busy {d['gpu_busy_pct']:.1f} % of the window")
    L.append("  note: kRenderGpu needs MH4N_GPU_COUNTERS (the renderer reads its clock only then)")
    p = r["publish"]
    L.append("  publication against the swap it shows (kPublishSwap >= kSwapCount; a swap is latched at a VBlank):")
    if p["n"] == 0:
        L.append("    absent: no swap with a publish in the window")
    else:
        L.append(f"    swap to publish: n={p['n']}  p50={_f(p['p50_us'])} us  p95={_f(p['p95_us'])} us  max={_f(p['max_us'])} us")
        L.append(f"    published later than one VBlank period ({p['period_us']:.0f} us), i.e. missed the next VBlank: "
                 f"{p['missed']} ({_f(p['missed_pct'], 1)} %); swaps with no publish yet: {p['unpublished']}; "
                 f"swaps shown inside a later publish: {p['coalesced']}")
    sv = p["since_vblank"]
    if sv["n"]:
        L.append(f"    kPublish after the last kVBlank: p50={_f(sv['p50_us'])} us  p95={_f(sv['p95_us'])} us")
    li = r["lists"]
    L.append("  GX lists (kRenderListIn to kRenderListOut: recorded and submitted):")
    if li["n"] == 0:
        L.append("    absent")
    else:
        L.append(f"    n={li['n']}  p50={_f(li['p50_us'])} us  p95={_f(li['p95_us'])} us  max={_f(li['max_us'])} us  "
                 f"{_f(li['us_per_s'])} us per s  {_f(li['us_per_frame'])} us per game frame; draws {li['draws_sum']}")
    L.append("")
    g = r["game"]
    L.append("5. THE GAME'S THREAD")
    q = g["queue_wait"]
    if q["n"] == 0:
        L.append("  kQueueWait (waited for the renderer's queue): absent")
    else:
        L.append(f"  kQueueWait (waited for the renderer's queue): n={q['n']}  p50={_f(q['p50_us'])} us  "
                 f"p95={_f(q['p95_us'])} us  max={_f(q['max_us'])} us; {_f(q['us_per_s'])} us per s, "
                 f"{_f(q['us_per_frame'])} us per game frame")
    i = g["idle"]
    if i["n"] == 0:
        L.append("  kGuestIdle (no guest thread to run): absent")
    else:
        L.append(f"  kGuestIdle (no guest thread to run): pairs={i['n']}  p50={_f(i['p50_us'])} us  p95={_f(i['p95_us'])} us  "
                 f"total {_f(i['sum_us'])} us = {i['pct']:.1f} % of the window")
    lm = g["limiter"]
    if lm["n"] == 0 and lm["sleep_n"] == 0:
        L.append("  frame limiter (kLimiterIn/Out, kSleep): absent")
    else:
        L.append(f"  frame limiter: pairs={lm['n']}  p50={_f(lm['p50_us'])} us  p95={_f(lm['p95_us'])} us; "
                 f"kSleep: n={lm['sleep_n']} total {_f(lm['sleep_sum_us'])} us")
    return "\n".join(L) + "\n"


def dump(entries, dump_s, dump_len=0.5):
    """Every mark in [dump_s, dump_s + dump_len) seconds since the first mark, one line each."""
    if not entries:
        return "The trace is empty.\n"
    t0 = entries[0][0]
    a = t0 + round(dump_s * 1e9)
    b = a + round(dump_len * 1e9)
    L = [f"timeline: {dump_s:.3f} .. {dump_s + dump_len:.3f} s since the first mark; time in ms from the span's start"]
    n = 0
    for ns, kind, value in entries:
        if a <= ns < b:
            L.append(f"{(ns - a) / 1e6:10.3f} ms  {_kind_name(kind):<20} {value}")
            n += 1
    L.append(f"{n} marks")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Report of 4u-native's pacing trace (MH4N_PACING_TRACE).")
    ap.add_argument("trace")
    ap.add_argument("--from-frame", type=int, default=None,
                    help="window start: the first kFrameStart whose value >= N (default %d when kFrameStart marks reach it, "
                         "else 60 %% into the run)" % DEFAULT_FROM_FRAME)
    ap.add_argument("--to-frame", type=int, default=None,
                    help="window end: the last kFrameStart whose value <= N (default: the end of the run)")
    ap.add_argument("--from-s", type=float, default=None,
                    help="window start, seconds since the first mark (overrides the frames)")
    ap.add_argument("--to-s", type=float, default=None, help="window end (overrides the frames; default: the end of the run)")
    ap.add_argument("--dump-s", type=float, default=None, help="print the marks of a span instead of the report")
    ap.add_argument("--dump-len", type=float, default=0.5, help="length of that span, seconds (default 0.5)")
    a = ap.parse_args(argv)
    try:
        with open(a.trace, "rb") as fh:
            data = fh.read()
    except OSError as e:
        print(f"pacing_report: cannot read {a.trace}: {e.strerror}", file=sys.stderr)
        return 2
    entries = parse_trace(data)
    if a.dump_s is not None:
        sys.stdout.write(dump(entries, a.dump_s, a.dump_len))
    else:
        sys.stdout.write(format_report(analyze(entries, a.from_s, a.to_s, a.from_frame, a.to_frame)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
