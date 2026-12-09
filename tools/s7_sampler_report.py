#!/usr/bin/env python3
"""Reader for the console's sampling profiler (MH4N_SAMPLER=<hz>, native/include/mh4n/sampler.h): the functions that hold the threads' time.

    python -I tools/s7_sampler_report.py LOG --nm NM [--top 25] [--thread mh4n-render]

LOG is a console log with the sampler's lines (`-` reads the standard input):
    sampler: module base=0x<address of __start__> ...
    sampler: thread=<name> base=0x<base> samples=N paused_fail=K window=W ...    a window of a thread, then its busiest 16-byte bins:
    sampler: pc=0x<offset> n=<count>                                             where the thread was
    sampler: lr=0x<offset> n=<count>                                             its link register (who called)
Offsets are from the module's base (the NRO links at 0). NM is the output of `aarch64-none-elf-nm -C -n --defined-only <the runner's ELF>` (run it in the NRO image, devkitA64's
binutils: the ELF is the one next to the NRO). Each bin is a function of that listing by the symbol that starts at or before its offset; the shares are of the thread's samples, and the
bins that the log does not list (only the busiest are written) are said as such. Windows of one thread add up. Standard library only; no game data in a listing of ours but names.
"""
import argparse
import bisect
import collections
import re
import sys

CODE_TYPES = set("TtWwiI")
MAX_GAP = 0x40000  # a bin farther than this past a symbol is not that symbol's

HEADER = re.compile(r"sampler: thread=(\S+) base=0x([0-9a-fA-F]+) samples=(\d+) paused_fail=(\d+) window=(\d+)")
BIN = re.compile(r"sampler: (pc|lr)=0x([0-9a-fA-F]+) n=(\d+)")
MODULE = re.compile(r"sampler: module base=0x([0-9a-fA-F]+)")
NM_LINE = re.compile(r"^([0-9a-fA-F]{8,16})\s+([A-Za-z])\s+(.+?)\s*$")


class ThreadData:
    def __init__(self):
        self.samples = 0
        self.paused_fail = 0
        self.windows = 0
        self.pc = collections.Counter()
        self.lr = collections.Counter()


def parse_nm(lines):
    """The code symbols of an `nm -n` listing: [(offset, name)], sorted, one a place."""
    out = []
    for line in lines:
        m = NM_LINE.match(line)
        if m and m.group(2) in CODE_TYPES:
            out.append((int(m.group(1), 16), m.group(3)))
    out.sort(key=lambda s: s[0])
    unique = []
    for addr, name in out:
        if not unique or unique[-1][0] != addr:
            unique.append((addr, name))
    return unique


def lookup(syms, offset):
    """The name of the symbol that starts at or before `offset`; `?` when there is none close enough."""
    i = bisect.bisect_right([s[0] for s in syms], offset) - 1
    if i < 0 or offset - syms[i][0] > MAX_GAP:
        return "?"
    return syms[i][1]


def parse_log(lines):
    """{thread name: ThreadData} (windows added up); the bins of a window follow its header."""
    data = {}
    current = None
    for line in lines:
        m = HEADER.search(line)
        if m:
            current = data.setdefault(m.group(1), ThreadData())
            current.samples += int(m.group(3))
            current.paused_fail += int(m.group(4))
            current.windows += 1
            continue
        m = BIN.search(line)
        if m and current is not None:
            (current.pc if m.group(1) == "pc" else current.lr)[int(m.group(2), 16)] += int(m.group(3))
    return data


def parse_base(lines):
    for line in lines:
        m = MODULE.search(line)
        if m:
            return int(m.group(1), 16)
    return None


def by_function(syms, bins, total):
    """[(function, count, percent of `total`)], the busiest first, and the samples in bins the log does not list as the last row."""
    counts = collections.Counter()
    for offset, n in bins.items():
        counts[lookup(syms, offset)] += n
    rows = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    pct = (lambda n: 100.0 * n / total) if total else (lambda n: 0.0)
    out = [(name, n, pct(n)) for name, n in rows]
    rest = total - sum(counts.values())
    if rest > 0:
        out.append(("(bins not listed)", rest, pct(rest)))
    return out


def _table(rows, top):
    shown = [r for r in rows if r[0] != "(bins not listed)"][:top]
    tail = [r for r in rows if r[0] == "(bins not listed)"]
    return "".join("  %5.1f%% %8d  %s\n" % (pct, n, name) for name, n, pct in shown + tail)


def report(data, syms, top=25, only=None):
    if not data:
        return "no sampler lines in the log\n"
    text = ""
    for name in sorted(data):
        if only is not None and name != only:
            continue
        d = data[name]
        text += "== %s: samples=%d windows=%d paused_fail=%d\n" % (name, d.samples, d.windows, d.paused_fail)
        text += "pc (where the thread was):\n" + _table(by_function(syms, d.pc, d.samples), top)
        text += "lr (who called):\n" + _table(by_function(syms, d.lr, d.samples), top)
    return text or "no sampler lines for %s\n" % only


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log", help="the console log, or - for the standard input")
    ap.add_argument("--nm", required=True, help="the output of nm -C -n --defined-only on the runner's ELF")
    ap.add_argument("--top", type=int, default=25, help="functions listed per table (default 25)")
    ap.add_argument("--thread", help="only this thread (its name, e.g. mh4n-render)")
    args = ap.parse_args(argv)
    log = sys.stdin.read().splitlines() if args.log == "-" else open(args.log, encoding="utf-8", errors="replace").read().splitlines()
    with open(args.nm, encoding="utf-8", errors="replace") as f:
        syms = parse_nm(f.read().splitlines())
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(report(parse_log(log), syms, top=args.top, only=args.thread))
    return 0


if __name__ == "__main__":
    sys.exit(main())
