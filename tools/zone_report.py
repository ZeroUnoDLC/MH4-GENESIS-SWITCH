#!/usr/bin/env python3
"""Parse Dekopon zone-profile blocks and mh4g perf lines from an nxlink log (S2-15, E28).

usage: zone_report.py <log> [first_block last_block]
Prints one summary line per block, then the per-zone mean (ms per frame) over the selected
blocks (1-based, inclusive), grouped by thread, plus the perf means over the same span.
"""
import re
import sys
from collections import defaultdict

log = open(sys.argv[1], encoding="utf-8", errors="replace").read().splitlines()
blocks = []          # (header, {thread: {zone: (pct, ms, calls)}}, [perf dicts before it])
perf = []
cur = None
thread = None
for line in log:
    if line.startswith("perf "):
        perf.append(dict(kv.split("=") for kv in line.split()[1:]))
        cur = None
        continue
    m = re.match(r"Zone profile over ([\d.]+) s, (\d+) frames:", line)
    if m:
        cur = {"secs": float(m.group(1)), "frames": int(m.group(2)), "zones": defaultdict(dict),
               "perf": perf}
        perf = []
        blocks.append(cur)
        continue
    if cur is None:
        continue
    m = re.match(r"\s+\[(\w+)\]", line)
    if m:
        thread = m.group(1)
        continue
    m = re.match(r"\s+([\d.]+)%\s+([\d.]+) ms/f\s+([\d.]+) calls/f\s+(.+)$", line)
    if m:
        cur["zones"][thread][m.group(4).strip()] = (float(m.group(1)), float(m.group(2)),
                                                    float(m.group(3)))

for i, b in enumerate(blocks, 1):
    fps = b["frames"] / b["secs"]
    emu = b["zones"].get("EmuThread", {})
    run = emu.get("Core/Run loop", (0, 0, 0))[1]
    gpu = sum(v[1] for k, v in emu.items() if k.split("/")[0] in ("GPU", "Vulkan", "Draw",
                                                                 "RasterizerCache"))
    p = b["perf"]
    cpu = sum(float(x["cpu_ms"]) for x in p) / len(p) if p else 0
    gms = sum(float(x["gpu_ms"]) for x in p) / len(p) if p else 0
    print(f"#{i:2d} {fps:5.1f} fps  run_loop={run:6.2f}  gpu_zones={gpu:6.2f}  "
          f"perf cpu_ms={cpu:6.2f} gpu_ms={gms:6.2f} ({len(p)} perf lines)")

if len(sys.argv) > 3:
    a, z = int(sys.argv[2]), int(sys.argv[3])
    sel = blocks[a - 1:z]
    print(f"\nMean over blocks {a}-{z} ({len(sel)} blocks):")
    keys = defaultdict(set)
    for b in sel:
        for t, zs in b["zones"].items():
            keys[t].update(zs)
    for t in keys:
        rows = []
        for k in keys[t]:
            vals = [b["zones"].get(t, {}).get(k, (0, 0, 0)) for b in sel]
            ms = sum(v[1] for v in vals) / len(sel)
            calls = sum(v[2] for v in vals) / len(sel)
            rows.append((ms, calls, k))
        rows.sort(reverse=True)
        print(f"  [{t}] total {sum(r[0] for r in rows):.3f} ms/f")
        for ms, calls, k in rows:
            print(f"    {ms:7.3f} ms/f  {calls:7.1f} calls/f  {k}")
    ps = [x for b in sel for x in b["perf"]]
    for key in ("vblank_ms", "cpu_ms", "gpu_ms", "svc_ms", "ipc_ms", "swap_ms", "other_ms",
                "game_fps", "speed"):
        vals = [float(x[key].rstrip("%")) for x in ps]
        print(f"  perf {key} mean={sum(vals) / len(vals):.2f} min={min(vals):.2f} "
              f"max={max(vals):.2f} (n={len(vals)})")
