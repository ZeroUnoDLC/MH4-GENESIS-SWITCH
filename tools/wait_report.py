#!/usr/bin/env python3
"""Resolve the mh4g-wait lines of a profiler run (S2-17) against the NRO's ELF symbols.

usage: wait_report.py <nxlink log> <symbols> [first last]

<symbols> is `aarch64-none-elf-nm -C -n --defined-only <citra_switch ELF>` of the same build.
The log's `mh4g: anchor ParseArgs=<address>` line gives where the NRO was loaded. The reports
first..last (1-based, inclusive; default all) are merged by stack, and each stack is printed
with its waits, milliseconds, reason, guest physical range and resolved frames. Return
addresses are looked up one byte back, inside the call that made them.
"""
import bisect
import re
import sys
from collections import defaultdict

log_path, sym_path = sys.argv[1], sys.argv[2]

symbols = []  # (address, name), sorted
for line in open(sym_path, encoding="utf-8", errors="replace"):
    parts = line.rstrip("\n").split(" ", 2)
    if len(parts) == 3 and parts[1] in "TtWw" and parts[0]:
        symbols.append((int(parts[0], 16), parts[2]))
symbols.sort()
addresses = [a for a, _ in symbols]
anchor_link = next((a for a, n in symbols if n.startswith("MH4G::ParseArgs(")), None)
if anchor_link is None:
    sys.exit("MH4G::ParseArgs is not in the symbols")


def resolve(link):
    """Name a return address (link-time) by the function holding the call before it."""
    i = bisect.bisect_right(addresses, link - 1) - 1
    if i < 0:
        return f"?{link:x}"
    address, name = symbols[i]
    return f"{name}+0x{link - address:x}"


anchor = None
reports = []  # each: {"secs", "waits", "ms", "stacks": [...]}
for line in open(log_path, encoding="utf-8", errors="replace"):
    m = re.match(r"mh4g: anchor ParseArgs=([0-9a-f]+)", line)
    if m:
        anchor = int(m.group(1), 16)
        continue
    m = re.match(r"mh4g-waits over ([\d.]+) s: (\d+) waits, ([\d.]+) ms, (\d+) stacks, (\d+) "
                 r"dropped", line)
    if m:
        reports.append({"secs": float(m.group(1)), "waits": int(m.group(2)),
                        "ms": float(m.group(3)), "dropped": int(m.group(5)), "stacks": []})
        continue
    m = re.match(r"mh4g-wait \d+: (\d+) waits ([\d.]+) ms (\S+)(?: range=([0-9a-f]+)-([0-9a-f]+))?"
                 r" stack(.*)$", line)
    if m and reports:
        reports[-1]["stacks"].append({
            "count": int(m.group(1)), "ms": float(m.group(2)), "kind": m.group(3),
            "range": (int(m.group(4), 16), int(m.group(5), 16)) if m.group(4) else None,
            "frames": tuple(int(x, 16) for x in m.group(6).split())})
if anchor is None:
    sys.exit("no 'mh4g: anchor' line in the log")
base = anchor - anchor_link

for i, r in enumerate(reports, 1):
    print(f"#{i:2d} {r['secs']:5.1f} s  {r['waits']:5d} waits  {r['ms']:8.2f} ms  "
          f"{r['ms'] / r['secs']:6.2f} ms/s  {len(r['stacks'])} stacks printed, "
          f"{r['dropped']} dropped")

first, last = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (1, len(reports))
sel = reports[first - 1:last]
secs = sum(r["secs"] for r in sel)
merged = defaultdict(lambda: {"count": 0, "ms": 0.0, "range": None})
for r in sel:
    for s in r["stacks"]:
        entry = merged[(s["kind"], s["frames"])]
        entry["count"] += s["count"]
        entry["ms"] += s["ms"]
        if s["range"]:
            lo, hi = s["range"]
            old = entry["range"]
            entry["range"] = (min(lo, old[0]), max(hi, old[1])) if old else (lo, hi)
total_ms = sum(r["ms"] for r in sel)
print(f"\nReports {first}-{last}: {secs:.1f} s, {sum(r['waits'] for r in sel)} waits, "
      f"{total_ms:.1f} ms ({total_ms / secs:.2f} ms/s); NRO base {base:#x}")
for (kind, frames), e in sorted(merged.items(), key=lambda kv: -kv[1]["ms"]):
    rng = f" range {e['range'][0]:08x}-{e['range'][1]:08x}" if e["range"] else ""
    print(f"\n{e['count']} waits, {e['ms']:.1f} ms ({e['ms'] / secs:.2f} ms/s), {kind}{rng}")
    for depth, ip in enumerate(frames):
        print(f"  {depth:2d} {resolve(ip - base)}")
