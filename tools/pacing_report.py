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
    # the GPU's own timeline (S7-05, 0067)
    64: "kGpuSubmit", 65: "kGpuSubmitUs", 66: "kGpuBegin", 67: "kGpuEnd", 68: "kPaceIn", 69: "kPaceOut",
    70: "kPresentSubmit", 71: "kPresentWait", 72: "kPresentQueueIn", 73: "kPresentQueueHeld", 74: "kPresentQueueOut",
    75: "kFenceSubmit", 76: "kGpuBeginSubmit", 77: "kGpuEndSubmit",
    # every submission's own span on the GPU (S7-05, 0069)
    78: "kSubmitGpuSeen", 79: "kSubmitGpuBegin", 80: "kSubmitGpuEnd",
}
K = {name: num for num, name in KINDS.items()}
# the kinds of the GPU's timeline: a trace made before they existed has none, and its report is the one it always was
GPU_KINDS = frozenset(range(64, 78))
# the kinds of the submissions' spans (0069): a trace made before them has none, and has no section 7, and does not list them as absent
SPAN_KINDS = frozenset(range(78, 81))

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
    "kGpuSubmit": _REN + " (or the presenter's thread for its composition)",
    "kGpuSubmitUs": _REN + " (or the presenter's thread for its composition)",
    "kGpuBegin": "marked at the GPU's time (converted to CLOCK_MONOTONIC) by whichever thread reads the timestamps",
    "kGpuEnd": "as kGpuBegin", "kGpuBeginSubmit": "as kGpuBegin", "kGpuEndSubmit": "as kGpuBegin",
    "kPaceIn": _REN, "kPaceOut": _REN,
    "kPresentSubmit": "presenter's thread", "kPresentWait": "presenter's thread", "kPresentQueueIn": "presenter's thread",
    "kPresentQueueHeld": "presenter's thread", "kPresentQueueOut": "presenter's thread",
    "kFenceSubmit": "the thread that exports a sync file",
    "kSubmitGpuSeen": "as kGpuBegin", "kSubmitGpuBegin": "as kGpuBegin", "kSubmitGpuEnd": "as kGpuBegin",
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


# ---- the GPU's timeline (0067) ------------------------------------------------------------------------------------------

NEAR_NS = 500_000  # a screen that begins this soon after its submission was waiting for nothing but it
HIST_BINS = ((0, "< 0.1 ms"), (100, "0.1-0.5 ms"), (500, "0.5-1 ms"), (1000, "1-2 ms"), (2000, "2-5 ms"),
             (5000, "5-10 ms"), (10000, ">= 10 ms"))


def _merge(intervals):
    """Overlapping or touching [begin, end] intervals as one."""
    out = []
    for b, e in sorted(intervals):
        if out and b <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([b, e])
    return out


def _overlap(intervals, a, b):
    """The length of [a, b] covered by disjoint, sorted [begin, end] intervals."""
    if b <= a:
        return 0
    i = bisect.bisect_right([x[1] for x in intervals], a)
    total = 0
    while i < len(intervals) and intervals[i][0] < b:
        total += max(0, min(b, intervals[i][1]) - max(a, intervals[i][0]))
        i += 1
    return total


def _ordered_pairs(opens, closes):
    """(open_ns, close_ns) of each open followed by the next close, in time order; an open never closed is dropped."""
    out, start = [], None
    for ns, is_open in sorted([(n, True) for n in opens] + [(n, False) for n in closes], key=lambda x: (x[0], not x[1])):
        if is_open:
            start = ns
        elif start is not None:
            out.append((start, ns))
            start = None
    return out


def analyze_gpu(entries, lo, hi, frame_marks):
    """The GPU's timeline of the window [lo, hi] (ns): busy intervals, idle gaps and why, the renderer's waits for the GPU, the
    submissions and the presenter's. Screens, submissions and waits are read from the whole file (one that straddles the window's
    edge is still paired) and counted in the window."""
    submits, submit_ends, us_at = {}, [], {}  # submits: timeline value -> [call began, call returned]
    begins, ends, begin_carry, pace_value = {}, {}, {}, {}
    pace_in, pace_out, p_submit, p_wait, q_in, q_held, q_out, fence = [], [], [], [], [], [], [], []
    for ns, kind, v in entries:
        if kind == K["kGpuSubmit"]:
            submits[v] = [ns, ns]
            submit_ends.append(ns)
        elif kind == K["kGpuSubmitUs"]:
            us_at[ns] = v
        elif kind == K["kGpuBegin"]:
            begins[v] = ns
        elif kind == K["kGpuEnd"]:
            ends[v] = ns
        elif kind == K["kGpuBeginSubmit"]:
            begin_carry[ns] = v
        elif kind == K["kPaceIn"]:
            pace_in.append(ns)
            pace_value[ns] = v
        elif kind == K["kPaceOut"]:
            pace_out.append(ns)
        elif kind == K["kPresentSubmit"]:
            p_submit.append(ns)
        elif kind == K["kPresentWait"]:
            p_wait.append(ns)
        elif kind == K["kPresentQueueIn"]:
            q_in.append(ns)
        elif kind == K["kPresentQueueHeld"]:
            q_held.append(ns)
        elif kind == K["kPresentQueueOut"]:
            q_out.append(ns)
        elif kind == K["kFenceSubmit"]:
            fence.append((ns, v))
    for span in submits.values():  # (the call began `us` before it returned)
        span[0] = span[1] - 1000 * us_at.get(span[1], 0)
    submit_ends.sort()

    def in_win(ns):
        return lo <= ns <= hi

    width_ns = max(hi - lo, 1)
    width_us = width_ns / 1000.0

    # the screens: a begin and an end of one sequence
    pairs, unpaired = [], 0
    for seq, b in begins.items():
        e = ends.get(seq)
        if e is None or e < b:
            unpaired += in_win(b)
        else:
            pairs.append((b, e))
    unpaired += sum(1 for seq, e in ends.items() if seq not in begins and in_win(e))
    busy = _merge([[b, e] for b, e in pairs])
    busy_us = sum(max(0, min(e, hi) - max(b, lo)) for b, e in busy) / 1000.0
    screens = sum(1 for b, e in pairs if e >= lo and b <= hi)

    # the gaps between busy intervals, each with the begin of the interval it ends and of the one before it
    gaps = [(e0, b1, b0) for (b0, e0), (b1, _) in zip(busy, busy[1:]) if b1 > e0]
    clipped = [(max(g0, lo), min(g1, hi), g0, g1, pb) for g0, g1, pb in gaps if g1 > lo and g0 < hi]
    sizes = [(c1 - c0) / 1000.0 for c0, c1, _, _, _ in clipped]
    hist = []
    for i, (edge, label) in enumerate(HIST_BINS):
        top = HIST_BINS[i + 1][0] if i + 1 < len(HIST_BINS) else float("inf")
        inside = [x for x in sizes if edge <= x < top]
        hist.append((label, len(inside), sum(inside)))
    idle_disjoint = [[c0, c1] for c0, c1, _, _, _ in clipped]
    idle_per_frame = []
    if frame_marks:
        for a, b in zip(frame_marks, frame_marks[1:]):
            idle_per_frame.append(_overlap(idle_disjoint, a, b) / 1000.0)

    # why: by the submission that carried the screen that ended the gap when the trace names it, else by the times
    causes = {"nothing_submitted": [0, 0.0], "stalled": [0, 0.0], "other": [0, 0.0]}
    exact = 0
    for c0, c1, g0, g1, prev_begin in clipped:
        value = begin_carry.get(g1)
        if value is not None and value in submits:
            exact += 1
            s_end = submits[value][1]
            why = "stalled" if s_end < g0 else ("nothing_submitted" if g1 - s_end <= NEAR_NS else "other")
        else:
            i = bisect.bisect_left(submit_ends, g0)
            if i < len(submit_ends) and abs(g1 - submit_ends[i]) <= NEAR_NS:
                why = "nothing_submitted"
            else:
                j = bisect.bisect_left(submit_ends, prev_begin)
                why = "stalled" if j < len(submit_ends) and submit_ends[j] < g0 else "other"
        causes[why][0] += 1
        causes[why][1] += (c1 - c0) / 1000.0

    # the presenter's work on the same queue
    p_in_win = [ns for ns in p_submit if in_win(ns)]
    with_submit = [0, 0.0]
    for c0, c1, g0, g1, _ in clipped:
        if any(g0 <= ns <= g1 for ns in p_in_win):
            with_submit[0] += 1
            with_submit[1] += (c1 - c0) / 1000.0
    holds = [(a, b) for a, b in _ordered_pairs(q_held, q_out) if in_win(a)]
    lock_waits = [(a, b) for a, b in _ordered_pairs(q_in, q_held) if in_win(a)]
    hold_merged = _merge([[a, b] for a, b in holds])
    presenter = {
        "submits": len(p_in_win), "waits": sum(1 for ns in p_wait if in_win(ns)),
        "hold": _stats([(b - a) / 1000.0 for a, b in holds], "_us"),
        "lock_wait": _stats([(b - a) / 1000.0 for a, b in lock_waits], "_us"),
        "fence": _stats([v for ns, v in fence if in_win(ns)], "_us"),
        "gaps_with_submit": tuple(with_submit),
        "hold_in_gaps_us": sum(_overlap(hold_merged, c0, c1) for c0, c1, _, _, _ in clipped) / 1000.0,
    }

    # the submission latency: from the call that carried the screen's first work to the screen's begin
    lags, before, worst_before, found = [], 0, 0.0, 0
    for b, e in pairs:
        if not in_win(b):
            continue
        value = begin_carry.get(b)
        if value is not None and value in submits:
            s_beg, s_end = submits[value]
            found += 1
        else:
            i = bisect.bisect_right(submit_ends, b) - 1
            if i < 0:
                continue
            s_beg = s_end = submit_ends[i]
        lags.append((b - s_end) / 1000.0)
        if b < s_beg:
            before += 1
            worst_before = max(worst_before, (s_beg - b) / 1000.0)
    latency = _stats(lags, "_us")
    latency.update({"before_submit": before, "worst_before_us": worst_before, "exact": found})

    sub_us = [us_at.get(ns, 0) for ns in submit_ends if in_win(ns)]
    submits_info = {"n": len(sub_us), "us": _stats(sub_us),
                    "per_frame": len(sub_us) / (len(frame_marks) - 1) if frame_marks and len(frame_marks) > 1 else None}

    # the renderer's waits for the GPU, and the GPU during them
    wait_pairs = [(a, b) for a, b in _ordered_pairs(pace_in, pace_out) if in_win(a)]
    gap_all = [[g0, g1] for g0, g1, _ in gaps]
    waited = idle_w = busy_w = mostly_idle = 0
    in_after, out_after = [], []
    for a, b in wait_pairs:
        dur = b - a
        idle_part = _overlap(gap_all, a, b)
        waited += dur
        idle_w += idle_part
        busy_w += _overlap(busy, a, b)
        mostly_idle += 2 * idle_part > dur
        v = pace_value.get(a)
        if v is not None and v in submits:
            in_after.append((a - submits[v][1]) / 1000.0)
            out_after.append((b - submits[v][1]) / 1000.0)
    pace = {
        "n": len(wait_pairs), "dur": _stats([(b - a) / 1000.0 for a, b in wait_pairs], "_us"),
        "sum_us": waited / 1000.0, "idle_us": idle_w / 1000.0, "busy_us": busy_w / 1000.0,
        "idle_pct": 100.0 * idle_w / waited if waited else None, "busy_pct": 100.0 * busy_w / waited if waited else None,
        "mostly_idle": mostly_idle, "pct_of_window": 100.0 * waited / width_ns,
        "since_submit_in": _stats(in_after, "_us"), "since_submit_out": _stats(out_after, "_us"),
    }
    gap_total = sum(sizes)
    return {
        "screens": screens, "unpaired": unpaired, "busy_us": busy_us, "busy_pct": 100.0 * busy_us / width_us,
        "gaps": {"n": len(clipped), "total_us": gap_total, "pct": 100.0 * gap_total / width_us, "hist": hist,
                 "causes": {k: tuple(v) for k, v in causes.items()}, "exact": exact, "sizes": _stats(sizes)},
        "idle_per_frame": _stats(idle_per_frame), "latency": latency, "submits": submits_info, "pace": pace,
        "presenter": presenter,
    }


SCREEN_CHECK_TOL_NS = 1000  # the conversion of ticks to the CPU's clock rounds to the ns: a screen's begin is inside a span to this


def analyze_spans(entries, lo, hi, frame_marks):
    """The window [lo, hi] (ns) seen through the span of EVERY submission to the queue (0069: kSubmitGpuSeen/Begin/End, each with
    the submission's timeline value). A span runs from the moment the GPU was free to start the submission (its waits had passed and
    the work before it had finished: kSubmitGpuBegin) to its last command (kSubmitGpuEnd); kSubmitGpuSeen is when the queue's front end
    reached it, so begin - seen is what it waited at its start. The submissions' calls (kGpuSubmit) and the presenter's compositions
    (kPresentSubmit) are read from the whole file, by the same value."""
    submits, us_at = {}, {}  # submits: timeline value -> [call began, call returned]
    seen, begin, end = {}, {}, {}
    presenter_values = set()
    screen_begin, screen_end, begin_carry, end_carry = {}, {}, {}, {}
    for ns, kind, v in entries:
        if kind == K["kGpuSubmit"]:
            submits[v] = [ns, ns]
        elif kind == K["kGpuSubmitUs"]:
            us_at[ns] = v
        elif kind == K["kSubmitGpuSeen"]:
            seen[v] = ns
        elif kind == K["kSubmitGpuBegin"]:
            begin[v] = ns
        elif kind == K["kSubmitGpuEnd"]:
            end[v] = ns
        elif kind == K["kPresentSubmit"]:
            presenter_values.add(v)
        elif kind == K["kGpuBegin"]:
            screen_begin[v] = ns
        elif kind == K["kGpuEnd"]:
            screen_end[v] = ns
        elif kind == K["kGpuBeginSubmit"]:
            begin_carry[ns] = v
        elif kind == K["kGpuEndSubmit"]:
            end_carry[ns] = v
    for span in submits.values():  # (the call began `us` before it returned)
        span[0] = span[1] - 1000 * us_at.get(span[1], 0)

    def in_win(ns):
        return lo <= ns <= hi

    width_ns = max(hi - lo, 1)
    width_us = width_ns / 1000.0

    # the spans: a begin and an end of one value
    spans, unpaired = [], 0
    for v, b in begin.items():
        e = end.get(v)
        if e is None or e < b:
            unpaired += in_win(b)
        else:
            spans.append((b, e, v))
    unpaired += sum(1 for v, e in end.items() if v not in begin and in_win(e))
    spans.sort()
    span_of = {v: (b, e) for b, e, v in spans}
    sub_in_win = [v for v, (_, returned) in submits.items() if in_win(returned)]
    with_span = sum(1 for v in sub_in_win if v in span_of)
    submits_info = {"n": len(sub_in_win), "with_span": with_span, "without_span": len(sub_in_win) - with_span, "unpaired": unpaired}

    # the union of the spans, and the gaps between them with the span that began each interval after one
    merged = []  # [begin, end, index of the span that began it]
    for i, (b, e, _) in enumerate(spans):
        if merged and b <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([b, e, i])
    busy_us = sum(max(0, min(e, hi) - max(b, lo)) for b, e, _ in merged) / 1000.0
    gaps = [(m0[1], m1[0], spans[m1[2]]) for m0, m1 in zip(merged, merged[1:]) if m1[0] > m0[1]]
    clipped = [(max(g0, lo), min(g1, hi), g0, g1, ender) for g0, g1, ender in gaps if g1 > lo and g0 < hi]
    sizes = [(c1 - c0) / 1000.0 for c0, c1, _, _, _ in clipped]
    hist = []
    for i, (edge, label) in enumerate(HIST_BINS):
        top = HIST_BINS[i + 1][0] if i + 1 < len(HIST_BINS) else float("inf")
        inside = [x for x in sizes if edge <= x < top]
        hist.append((label, len(inside), sum(inside)))
    idle_disjoint = [[c0, c1] for c0, c1, _, _, _ in clipped]
    idle_per_frame = []
    if frame_marks:
        for a, b in zip(frame_marks, frame_marks[1:]):
            idle_per_frame.append(_overlap(idle_disjoint, a, b) / 1000.0)
    gap_total = sum(sizes)
    gaps_info = {"n": len(clipped), "total_us": gap_total, "pct": 100.0 * gap_total / (width_us or 1.0), "hist": hist,
                 "sizes": _stats(sizes), "per_frame": _stats(idle_per_frame)}

    # what ended each gap: a submission that was already submitted when the gap began waited (for a semaphore at its start, or for the
    # queue); one submitted after had not been given to the GPU: it had nothing to run
    waited, not_waited, unknown, held = [0, 0.0], [0, 0.0], [0, 0.0], 0.0
    by_presenter, by_renderer = [0, 0.0], [0, 0.0]
    for c0, c1, g0, g1, (sb, se, value) in clipped:
        dur = (c1 - c0) / 1000.0
        if value in presenter_values:
            by_presenter[0] += 1
            by_presenter[1] += dur
        else:
            by_renderer[0] += 1
            by_renderer[1] += dur
        call = submits.get(value)
        if call is None:
            unknown[0] += 1
            unknown[1] += dur
        elif call[0] <= g0:
            waited[0] += 1
            waited[1] += dur
            s_seen = seen.get(value, sb)
            held += max(0, min(c1, sb) - max(c0, s_seen)) / 1000.0
        else:
            not_waited[0] += 1
            not_waited[1] += dur
    enders = {"waited": tuple(waited), "not_waited": tuple(not_waited), "unknown": tuple(unknown), "held_us": held,
              "by_presenter": tuple(by_presenter), "by_renderer": tuple(by_renderer)}

    # the time inside the spans, by owner (each span clipped to the window; the spans of one owner can overlap each other a little)
    owner_us = {"presenter": 0.0, "renderer": 0.0}
    for b, e, v in spans:
        owner_us["presenter" if v in presenter_values else "renderer"] += max(0, min(e, hi) - max(b, lo)) / 1000.0
    owners = {"presenter_us": owner_us["presenter"], "renderer_us": owner_us["renderer"],
              "presenter_pct": 100.0 * owner_us["presenter"] / (width_us or 1.0),
              "renderer_pct": 100.0 * owner_us["renderer"] / (width_us or 1.0)}

    # the presenter's composition on the GPU: per submission and per game frame
    mine = [(b, e) for b, e, v in spans if v in presenter_values]
    per_span = [(e - b) / 1000.0 for b, e in mine if in_win(b)]
    pres_merged = _merge([[b, e] for b, e in mine])
    per_frame = []
    if frame_marks:
        for a, b in zip(frame_marks, frame_marks[1:]):
            per_frame.append(_overlap(pres_merged, a, b) / 1000.0)
    presenter = {"spans": _stats(per_span), "per_frame": _stats(per_frame)}

    # the wait at the start of a submission: the GPU had seen it, and it was not free to start
    waits = {"renderer": [], "presenter": []}
    for b, _, v in spans:
        if in_win(b) and v in seen:
            waits["presenter" if v in presenter_values else "renderer"].append(max(0, b - seen[v]) / 1000.0)
    start_wait = {key: _stats(vals) for key, vals in waits.items()}

    # the check of section 6's pairing, from outside it: a screen's Begin is a command of the submission its kGpuBeginSubmit names, and
    # its End of the one kGpuEndSubmit names, so each must lie inside the span of that submission
    n = inside = end_n = end_inside = 0
    for seq, b in screen_begin.items():
        value = begin_carry.get(b)
        if not in_win(b) or value not in span_of:
            continue
        n += 1
        s0, s1 = span_of[value]
        inside += s0 - SCREEN_CHECK_TOL_NS <= b <= s1 + SCREEN_CHECK_TOL_NS
        e = screen_end.get(seq)
        evalue = end_carry.get(e) if e is not None else None
        if evalue in span_of:
            end_n += 1
            e0, e1 = span_of[evalue]
            end_inside += e0 - SCREEN_CHECK_TOL_NS <= e <= e1 + SCREEN_CHECK_TOL_NS
    screen_check = {"n": n, "inside": inside, "end_n": end_n, "end_inside": end_inside}
    return {"submits": submits_info, "busy_us": busy_us, "busy_pct": 100.0 * busy_us / (width_us or 1.0), "gaps": gaps_info,
            "enders": enders, "owners": owners, "presenter": presenter, "start_wait": start_wait, "screen_check": screen_check}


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
    frame_marks = None  # the frame marks of the window, for the GPU's per-frame numbers
    fr = {"source": src, "n": 0, "hist": {0: 0, 1: 0, 2: 0, 3: 0, 4: 0}, "fps": None, "mean_vblanks": None,
          "pct_2_or_3": None, "by_vblanks": {}}
    if src:
        ft = [ns for ns, _ in by[K[src]]]
        frame_marks = ft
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
    r["gpu"] = analyze_gpu(entries, lo, hi, frame_marks) if GPU_KINDS & counts_all.keys() else None
    r["spans"] = analyze_spans(entries, lo, hi, frame_marks) if SPAN_KINDS & counts_all.keys() else None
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
    # (the GPU timeline's kinds are named as absent only in a trace that has some of them: before them, this line was the same)
    absent = [n for k, n in KINDS.items() if n not in present and (r["gpu"] is not None or k not in GPU_KINDS) and
              (r["spans"] is not None or k not in SPAN_KINDS)]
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
    if r["gpu"] is not None:
        L.append("")
        L.extend(_format_gpu(r["gpu"], w))
    if r["spans"] is not None:
        L.append("")
        L.extend(_format_spans(r["spans"]))
    return "\n".join(L) + "\n"


def _format_gpu(g, w):
    """Section 6: the GPU's timeline (analyze_gpu), as lines."""
    L = ["6. THE GPU'S TIMELINE (kGpuBegin..kGpuEnd of each renderer screen, on the CPU's clock: the run's log line \"GPU timeline: "
         "... known within\" says how well; a gap shorter than that is not to be trusted)"]
    L.append(f"  screens: {g['screens']} (begin or end without its pair: {g['unpaired']}). GPU busy by their timestamps: "
             f"{_f(g['busy_us'])} us = {g['busy_pct']:.1f} % of the window (the union of the screens)")
    gp = g["gaps"]
    if gp["n"] == 0:
        L.append("  idle gaps between screens: none in the window")
    else:
        L.append(f"  idle gaps between screens: n={gp['n']}  total {_f(gp['total_us'])} us = {gp['pct']:.1f} % of the window; "
                 f"gap p50={_f(gp['sizes']['p50'])} us  p95={_f(gp['sizes']['p95'])} us  max={_f(gp['sizes']['max'])} us")
    pf = g["idle_per_frame"]
    if pf["n"]:
        L.append(f"  idle per game frame (the gaps inside it): p50={_f(pf['p50'])} us  p95={_f(pf['p95'])} us  "
                 f"max={_f(pf['max'])} us  ({pf['n']} frames)")
    else:
        L.append("  idle per game frame: absent (no frame marks in the window)")
    L.append("  gap sizes:")
    for label, n, us in gp["hist"]:
        L.append(f"    {label:>11} {n:>7} gaps {_f(us):>10} us")
    c = gp["causes"]
    total = gp["total_us"] or 1.0
    how = "by the submission each begin names" if gp["exact"] == gp["n"] and gp["n"] else (
        f"by the submission each begin names for {gp['exact']} of {gp['n']}, the rest by their times")
    L.append(f"  why the GPU was idle ({how}; a gap is put with the cause of the screen that ended it):")
    for key, label in (("nothing_submitted", "nothing submitted yet (the screen began within 0.5 ms of its submission, "
                                              "made after the gap began)"),
                       ("stalled", "already submitted, not started (the work was queued before the gap began: a dependency, "
                                   "a semaphore or the queue's lock)"),
                       ("other", "other (submitted during the gap but begun later)")):
        n, us = c[key]
        L.append(f"    {label}: {n} gaps, {_f(us)} us = {100.0 * us / total:.1f} % of the idle time")
    pr_ = g["presenter"]
    lat = g["latency"]
    if lat["n"] == 0:
        L.append("  submission latency (the call that carried a screen's first work to its begin): absent")
    else:
        L.append(f"  submission latency (the call that carried a screen's first work, as it returned, to the screen's begin; "
                 f"{lat['exact']} of {lat['n']} by the submission it names): p50={_f(lat['p50_us'])} us  p95={_f(lat['p95_us'])} us  "
                 f"max={_f(lat['max_us'])} us")
        if lat["before_submit"]:
            L.append(f"  WARNING: {lat['before_submit']} screens BEGAN BEFORE ITS SUBMISSION BEGAN (by up to "
                     f"{_f(lat['worst_before_us'])} us): the GPU's clock is not placed on the CPU's within that much; "
                     f"read the gaps shorter than it as unknown")
    sb = g["submits"]
    if sb["n"] == 0:
        L.append("  submissions to the queue (kGpuSubmit): absent")
    else:
        per = f", {sb['per_frame']:.1f} per game frame" if sb["per_frame"] is not None else ""
        L.append(f"  submissions to the queue (kGpuSubmit, the presenter's included): n={sb['n']}{per}; the call took "
                 f"p50={_f(sb['us']['p50'])} us  p95={_f(sb['us']['p95'])} us  max={_f(sb['us']['max'])} us "
                 "(the wait for the queue's lock is in it)")
    pc = g["pace"]
    if pc["n"] == 0:
        L.append("  the renderer's waits for the GPU: kPaceIn/kPaceOut: absent")
    else:
        L.append(f"  the renderer's waits for the GPU (kPaceIn..kPaceOut, PaceGpu): n={pc['n']}  p50={_f(pc['dur']['p50_us'])} us  "
                 f"p95={_f(pc['dur']['p95_us'])} us  total {_f(pc['sum_us'])} us = {pc['pct_of_window']:.1f} % of the window")
        L.append(f"    during them the GPU was busy for {_f(pc['busy_pct'], 1)} % of it, and the GPU was idle for "
                 f"{_f(pc['idle_pct'], 1)} % of it (the rest is outside the screens' timestamps); {pc['mostly_idle']} of "
                 f"{pc['n']} waits had the GPU idle for more than half. A wait with the GPU idle is not a wait for GPU "
                 f"work the timestamps cover")
        if pc["since_submit_in"]["n"]:
            L.append(f"    the submission waited for was made {_f(pc['since_submit_in']['p50_us'])} us (p50) before the wait began "
                     f"and was done {_f(pc['since_submit_out']['p50_us'])} us (p50) after it was made "
                     f"(p95 {_f(pc['since_submit_out']['p95_us'])})")
    if pr_["submits"] == 0 and pr_["hold"]["n"] == 0 and pr_["waits"] == 0:
        L.append("  presenter: no kPresentSubmit, kPresentWait or kPresentQueue marks in the window")
    else:
        L.append(f"  presenter: {pr_['submits']} composition submissions (also in kGpuSubmit), {pr_['waits']} waits on the "
                 f"renderer's timeline; {pr_['gaps_with_submit'][0]} idle gaps ({_f(pr_['gaps_with_submit'][1])} us) have "
                 "one of its submissions inside: the GPU is not idle there, its work is not in the timestamps")
        if pr_["hold"]["n"]:
            L.append(f"    it held the queue for its signal and present (kPresentQueueHeld..Out): n={pr_['hold']['n']}  "
                     f"p50={_f(pr_['hold']['p50_us'])} us  p95={_f(pr_['hold']['p95_us'])} us  max={_f(pr_['hold']['max_us'])} us; "
                     f"waited for the lock p50={_f(pr_['lock_wait']['p50_us'])} us p95={_f(pr_['lock_wait']['p95_us'])} us; "
                     f"{_f(pr_['hold_in_gaps_us'])} us of the holds fall inside idle gaps")
        if pr_["fence"]["n"]:
            L.append(f"    sync-file exports (kFenceSubmit): n={pr_['fence']['n']}  p50={_f(pr_['fence']['p50_us'])} us  "
                     f"max={_f(pr_['fence']['max_us'])} us")
    return L


def _format_spans(g):
    """Section 7: every submission's span on the GPU (analyze_spans), as lines."""
    L = ["7. EVERY SUBMISSION ON THE GPU (kSubmitGpuSeen, kSubmitGpuBegin, kSubmitGpuEnd of each submission to the queue, on the CPU's "
         "clock; a span runs from the moment the GPU was free to start the submission, its waits passed and the work before it done, "
         "to its last command)"]
    sb = g["submits"]
    L.append(f"  submissions to the queue in the window: {sb['n']}; with a span: {sb['with_span']}; without one: {sb['without_span']} "
             f"(none should lack one: a full ring, or a span still being read at the end); span marks without their pair: {sb['unpaired']}")
    L.append(f"  GPU busy by the union of the submissions' spans: {_f(g['busy_us'])} us = {g['busy_pct']:.1f} % of the window "
             "(section 6's screens are inside them)")
    gp = g["gaps"]
    if gp["n"] == 0:
        L.append("  idle gaps between the spans: none in the window")
    else:
        L.append(f"  idle gaps between the spans: n={gp['n']}  total {_f(gp['total_us'])} us = {gp['pct']:.1f} % of the window; "
                 f"gap p50={_f(gp['sizes']['p50'])} us  p95={_f(gp['sizes']['p95'])} us  max={_f(gp['sizes']['max'])} us")
    pf = gp["per_frame"]
    if pf["n"]:
        L.append(f"  idle per game frame (the gaps inside it): p50={_f(pf['p50'])} us  p95={_f(pf['p95'])} us  max={_f(pf['max'])} us  "
                 f"({pf['n']} frames)")
    else:
        L.append("  idle per game frame: absent (no frame marks in the window)")
    L.append("  gap sizes:")
    for label, n, us in gp["hist"]:
        L.append(f"    {label:>11} {n:>7} gaps {_f(us):>10} us")
    e = g["enders"]
    total = gp["total_us"] or 1.0
    L.append("  what ended each gap, by the submission whose span began after it (a gap is put with that submission):")
    for key, label in (("waited", "already submitted before the gap began (it waited: a semaphore at its start, or the queue)"),
                       ("not_waited", "submitted after the gap began (the GPU had nothing to run)"),
                       ("unknown", "no kGpuSubmit mark for it")):
        n, us = e[key]
        L.append(f"    {label}: {n} gaps, {_f(us)} us = {100.0 * us / total:.1f} % of the idle time")
    if e["waited"][0]:
        L.append(f"    of the time of the gaps that waited, {_f(e['held_us'])} us lies between the GPU seeing the submission "
                 "(kSubmitGpuSeen) and its start (kSubmitGpuBegin): held at its own start")
    for key, label in (("by_presenter", "the presenter's composition"), ("by_renderer", "a renderer submission")):
        n, us = e[key]
        L.append(f"    ended by {label}: {n} gaps, {_f(us)} us = {100.0 * us / total:.1f} % of the idle time")
    o = g["owners"]
    L.append(f"  time inside the spans: the presenter's composition {_f(o['presenter_us'])} us = {o['presenter_pct']:.1f} % of the "
             f"window; the renderer's submissions {_f(o['renderer_us'])} us = {o['renderer_pct']:.1f} % (a submission is the presenter's "
             "when its value is a kPresentSubmit's)")
    p = g["presenter"]
    if p["spans"]["n"] == 0:
        L.append("  the presenter's composition on the GPU: no span in the window")
    else:
        L.append(f"  the presenter's composition on the GPU: per submission p50={_f(p['spans']['p50'])} us  p95={_f(p['spans']['p95'])} us  "
                 f"max={_f(p['spans']['max'])} us (n={p['spans']['n']}); per game frame p50={_f(p['per_frame']['p50'])} us  "
                 f"p95={_f(p['per_frame']['p95'])} us ({p['per_frame']['n']} frames)")
    for key, label in (("renderer", "the renderer's"), ("presenter", "the presenter's")):
        w = g["start_wait"][key]
        if w["n"]:
            L.append(f"  wait at the start (kSubmitGpuBegin - kSubmitGpuSeen), {label}: n={w['n']}  p50={_f(w['p50'])} us  "
                     f"p95={_f(w['p95'])} us  max={_f(w['max'])} us")
    c = g["screen_check"]
    if c["n"] == 0:
        L.append("  screens with a begin and its carrier's span: none in the window")
    else:
        L.append(f"  screens whose begin lies inside the span of the submission kGpuBeginSubmit names: {c['inside']} of {c['n']}; "
                 f"whose end lies inside the span of the one kGpuEndSubmit names: {c['end_inside']} of {c['end_n']} "
                 "(a screen's pairing in section 6 is right when these are all)")
    return L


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
