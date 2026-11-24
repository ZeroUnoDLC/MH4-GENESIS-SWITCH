"""S4-02: turns the console's captures (`--shots`, runtime/dekopon/mh4g_runtime.cpp) into PNGs.

The NRO prints each capture on stdout, which nxlink -s forwards to the PC:

    mh4g-shot <id> ab=<state> mul=<mode> res=<scale> at=<s> w=<w> h=<h> raw=<n> zstd=<n> lines=<n>
    mh4g-shotdata <id> <base64 of the zstd frame>      (several)
    mh4g-shotend <id>

The pixels are both screens at the internal resolution, top above bottom, in BGRA. This script
writes one PNG per capture, named after the perf line it follows (0-based), the --ab state, the
multiplication mode, the resolution and the second of the state, and per --ab cycle a comparison
sheet: the states side by side at the same second, and below each one its difference from the
cycle's first state, amplified. It also prints how much each state differs from the first one of
its cycle and, as the baseline of what moves by itself, how much the first state differs from
itself one cycle later.

The captures show the game: keep them out of the repository (AGENTS.md, point 5).

usage: mh4g_shots.py <log> [<output folder>]   (default: a shots folder next to the log)
"""
import base64
import collections
import pathlib
import re
import sys

import zstandard
from PIL import Image, ImageChops, ImageDraw

HEAD_RE = re.compile(r"mh4g-shot (\d+) ab=(-?\d+) mul=(-?\d+) res=(\d+) at=(\d+) w=(\d+) h=(\d+) "
                     r"raw=(\d+) zstd=(\d+)")
MUL = {0: "plain", 1: "rule", 2: "zero"}
TOP_H = 240        # top screen height at 1x; the bottom screen follows it
GAIN = 4           # amplification of the difference images
THRESHOLD = 24     # a pixel "differs" when a channel moves more than this
SHEET_WIDTH = 1600  # the comparison sheets are scaled down to fit this width


def read_shots(log):
    shots, parts, perf = {}, collections.defaultdict(list), 0
    with open(log, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("perf "):
                perf += 1
            elif line.startswith("mh4g-shotdata "):
                _, sid, data = line.split(" ", 2)
                parts[int(sid)].append(data.strip())
            elif line.startswith("mh4g-shotend "):
                sid = int(line.split()[1])
                if sid in shots:
                    shots[sid]["data"] = "".join(parts.pop(sid, []))
            elif line.startswith("mh4g-shot "):
                m = HEAD_RE.match(line)
                if m:
                    sid, state, mul, res, at, w, h, raw, packed = (int(x) for x in m.groups())
                    # perf: the 0-based index of the last perf line before the capture.
                    shots[sid] = dict(id=sid, state=state, mul=mul, res=res, at=at, w=w, h=h,
                                      raw=raw, packed=packed, perf=perf - 1)
    return [s for s in sorted(shots.values(), key=lambda s: s["id"]) if "data" in s]


def decode(shot):
    packed = base64.b64decode(shot["data"])
    if len(packed) != shot["packed"]:
        raise ValueError(f"capture {shot['id']}: {len(packed)} bytes of zstd, expected {shot['packed']}")
    pixels = zstandard.ZstdDecompressor().decompress(packed, max_output_size=shot["raw"])
    if len(pixels) != shot["raw"]:
        raise ValueError(f"capture {shot['id']}: {len(pixels)} bytes of pixels, expected {shot['raw']}")
    return Image.frombuffer("RGBA", (shot["w"], shot["h"]), pixels, "raw", "BGRA", 0, 1).convert("RGB")


def name(shot):
    return (f"{shot['id']:04d}-p{shot['perf']}-ab{shot['state']}-{MUL.get(shot['mul'], 'setting')}"
            f"-x{shot['res']}-t{shot['at']}")


def compare(a, b, split):
    """Mean absolute difference (0-255) and share of differing pixels, top and bottom screen."""
    out = []
    for box in ((0, 0, a.width, split), (0, split, a.width, a.height)):
        diff = ImageChops.difference(a.crop(box), b.crop(box)).convert("L")
        hist = diff.histogram()
        n = sum(hist)
        out.append((sum(i * c for i, c in enumerate(hist)) / n, 100 * sum(hist[THRESHOLD + 1:]) / n))
    return out


def sheet(row, images, path):
    """The states side by side, each with its difference from the first one below it."""
    first = images[row[0]["id"]]
    w, h = first.size
    label_h = 18
    out = Image.new("RGB", (w * len(row), 2 * (h + label_h)), "black")
    draw = ImageDraw.Draw(out)
    for col, shot in enumerate(row):
        img = images[shot["id"]]
        diff = ImageChops.difference(img, first).point(lambda v: min(255, v * GAIN))
        x = col * w
        draw.text((x + 4, 3), f"#{shot['id']} ab={shot['state']} {MUL.get(shot['mul'], '?')} "
                              f"x{shot['res']} t={shot['at']}s p{shot['perf']}", fill="white")
        out.paste(img, (x, label_h))
        draw.text((x + 4, h + label_h + 3), f"|diff| x{GAIN} vs #{row[0]['id']}", fill="white")
        out.paste(diff, (x, h + 2 * label_h))
    if out.width > SHEET_WIDTH:
        scale = SHEET_WIDTH / out.width
        out = out.resize((SHEET_WIDTH, round(out.height * scale)), Image.LANCZOS)
    out.save(path)


def main():
    log = pathlib.Path(sys.argv[1])
    folder = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else log.parent / "shots"
    folder.mkdir(parents=True, exist_ok=True)
    shots = read_shots(log)
    images = {}
    for shot in shots:
        try:
            images[shot["id"]] = decode(shot)
        except (ValueError, zstandard.ZstdError) as error:
            print(f"skipped: {error}")
            continue
        images[shot["id"]].save(folder / f"{name(shot)}.png")
    shots = [s for s in shots if s["id"] in images]
    print(f"{len(shots)} captures in {folder}")

    # Cycles: a new one starts whenever the --ab state goes back or the resolution changes.
    cycles, current = [], []
    for shot in shots:
        if current and (shot["state"] < current[-1]["state"] or shot["res"] != current[-1]["res"]):
            cycles.append(current)
            current = []
        current.append(shot)
    if current:
        cycles.append(current)

    print(f"\n{'ciclo':>5} {'res':>3} {'t':>3} {'estado':16} {'arriba |d|':>10} {'arriba %':>8} "
          f"{'abajo |d|':>9} {'abajo %':>7}   (contra el primer estado del ciclo)")
    for c, cycle in enumerate(cycles):
        by_at = collections.defaultdict(list)
        for shot in cycle:
            by_at[shot["at"]].append(shot)
        for at, row in sorted(by_at.items()):
            row.sort(key=lambda s: s["state"])
            sheet(row, images, folder / f"cmp-x{row[0]['res']}-c{c:02d}-t{at}.png")
            first = images[row[0]["id"]]
            split = TOP_H * row[0]["res"]
            for shot in row[1:]:
                if images[shot["id"]].size != first.size:
                    continue
                (td, tp), (bd, bp) = compare(images[shot["id"]], first, split)
                label = f"ab{shot['state']} {MUL.get(shot['mul'], '?')}"
                print(f"{c:5} {shot['res']:3} {at:3} {label:16} {td:10.2f} {tp:8.2f} {bd:9.2f} {bp:7.2f}")
            # Baseline: the first state against itself in the next cycle, same second.
            if c + 1 < len(cycles):
                twin = [s for s in cycles[c + 1] if s["at"] == at and s["state"] == row[0]["state"]]
                if twin and images[twin[0]["id"]].size == first.size:
                    (td, tp), (bd, bp) = compare(images[twin[0]["id"]], first, split)
                    label = f"ab{row[0]['state']} next cycle"
                    print(f"{c:5} {row[0]['res']:3} {at:3} {label:16} {td:10.2f} {tp:8.2f} "
                          f"{bd:9.2f} {bp:7.2f}")


if __name__ == "__main__":
    main()
