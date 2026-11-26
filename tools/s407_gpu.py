#!/usr/bin/env python3
"""S4-07: GPU time per game frame from the PresentMon captures of tools/s407_capture.ps1.

Each capture is a CSV named <program>-<scene>-<resolution>.csv, e.g. azahar-aldea-2x.csv or
4un-aldea-2x.csv (docs/testing/s4-07-comparacion-renderers.md). For each one it prints the frames
presented per second, the share of the time the program kept the GPU busy (MsGPUBusy, any engine,
any API), and the GPU milliseconds per game frame:

    GPU ms per game frame = GPU busy ms per second / game frames per second

4u-native (MH4U.exe) runs with a frame limit of 30 and no frame generation, so each present is a game
frame. Azahar presents every 3DS VBlank whether the game drew or not, so its game frames per second
come from its "App: N FPS" counter, given with --fps (e.g. --fps azahar-aldea-2x=30).

Then it pairs the captures of the same scene and resolution: Azahar / 4u-native >= 1.5 is ADR-001's
signal to reopen condition 2.

    python3 tools/s407_gpu.py [--fps NAME=FPS ...] [CSV or directory ...]
"""
from __future__ import annotations

import argparse
import csv
import os
import statistics
import sys

DEFAULT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "artifacts", "S4-07-pc", "capturas")
PROGRAMS = {"azahar": "azahar.exe", "4un": "MH4U.exe"}


def number(text: str) -> float | None:
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def read_capture(path: str, exe: str) -> dict | None:
    gaps, busy = [], []
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r.get("Application", "").lower() == exe.lower()]
    # The first row's gap reaches back before the capture started.
    for r in rows[1:]:
        gap, gpu = number(r.get("MsBetweenPresents")), number(r.get("MsGPUBusy"))
        if gap is None:
            continue
        gaps.append(gap)
        busy.append(gpu if gpu is not None else 0.0)
    span_ms = sum(gaps)
    if span_ms <= 0:
        return None
    q = statistics.quantiles(busy, n=20) if len(busy) >= 20 else [float("nan")] * 19
    return {
        "frames": len(gaps),
        "seconds": span_ms / 1000,
        "presents_per_s": len(gaps) * 1000 / span_ms,
        "busy_share": sum(busy) / span_ms,
        "busy_ms_per_s": 1000 * sum(busy) / span_ms,
        "p50": statistics.median(busy),
        "p95": q[18],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", default=[DEFAULT_DIR])
    ap.add_argument("--fps", action="append", default=[], metavar="NAME=FPS",
                    help="game frames per second of a capture (Azahar's App counter)")
    args = ap.parse_args()

    fps = {}
    for item in args.fps:
        name, _, value = item.partition("=")
        fps[name] = float(value)

    files = []
    for p in args.paths:
        if os.path.isdir(p):
            files += sorted(os.path.join(p, n) for n in os.listdir(p) if n.lower().endswith(".csv"))
        else:
            files.append(p)

    per_frame: dict[tuple[str, str], float] = {}
    print(f"{'captura':<22} {'s':>5} {'pres/s':>7} {'GPU %':>6} {'p50':>6} {'p95':>6} {'FPS':>5} {'ms/cuadro':>9}")
    for path in files:
        name = os.path.splitext(os.path.basename(path))[0]
        program, _, scene = name.partition("-")
        exe = PROGRAMS.get(program)
        if exe is None:
            print(f"{name:<22} programa desconocido (azahar-… o 4un-…)")
            continue
        c = read_capture(path, exe)
        if c is None:
            print(f"{name:<22} sin cuadros de {exe}")
            continue
        game_fps = fps.get(name, c["presents_per_s"] if program == "4un" else None)
        ms = c["busy_ms_per_s"] / game_fps if game_fps else None
        if ms is not None:
            per_frame[(program, scene)] = ms
        print(f"{name:<22} {c['seconds']:>5.1f} {c['presents_per_s']:>7.1f} {100 * c['busy_share']:>6.1f} "
              f"{c['p50']:>6.2f} {c['p95']:>6.2f} {game_fps or float('nan'):>5.1f} "
              + (f"{ms:>9.2f}" if ms is not None else f"{'falta --fps':>9}"))

    scenes = sorted({s for _, s in per_frame})
    if scenes:
        print(f"\n{'escena':<14} {'Azahar':>8} {'4u-native':>10} {'Azahar/4un':>11}")
        for s in scenes:
            a, n = per_frame.get(("azahar", s)), per_frame.get(("4un", s))
            ratio = f"{a / n:>11.2f}" if a and n else f"{'—':>11}"
            print(f"{s:<14} {a or float('nan'):>8.2f} {n or float('nan'):>10.2f} {ratio}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
