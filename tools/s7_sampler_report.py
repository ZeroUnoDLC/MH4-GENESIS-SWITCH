#!/usr/bin/env python3
"""Reader for the console's sampling profiler (MH4N_SAMPLER=<hz>, native/include/mh4n/sampler.h): the functions that hold the threads' time.

    python -I tools/s7_sampler_report.py LOG --nm NM [--top 25] [--thread mh4n-render] [--base auto --elf ELF | --base 0xBASE] [--windows A-B] [--chains N] [--callers FUNC [--ours REGEX]]

LOG is a console log with the sampler's lines (`-` reads the standard input):
    sampler: module base=0x<address of __start__> ...
    sampler: thread=<name> base=0x<base> samples=N paused_fail=K window=W ...    a window of a thread, then its busiest 16-byte bins:
    sampler: pc=0x<offset> n=<count>                                             where the thread was
    sampler: lr=0x<offset> n=<count>                                             its link register (who called)
    sampler: chain n=<count> 0x<pc>|0x<lr>|0x<r1>|...                            (0153) a call chain: the pc's bin, the link register, the return addresses of the frame records
Offsets are from the module's base (the NRO links at 0). A log whose base was printed 0x0 (0149: `__start__` is not relocated) holds absolute addresses: `--base auto --elf ELF` finds the base from the
ELF's code (the bins that follow a bl or blr: the link register's bin holds the address after a call), `--base 0x..` gives it. `--windows A-B` keeps the windows A to B of each thread (the header's `window=`). NM is the output of `aarch64-none-elf-nm -C -n --defined-only <the runner's ELF>` (run it in the NRO image, devkitA64's
binutils: the ELF is the one next to the NRO). Each bin is a function of that listing by the symbol that starts at or before its offset; the shares are of the thread's samples, and the
bins that the log does not list (only the busiest are written) are said as such. Windows of one thread add up. Standard library only; no game data in a listing of ours but names.
"""
import argparse
import bisect
import collections
import re
import struct
import sys

CODE_TYPES = set("TtWwiI")
MAX_GAP = 0x40000  # a bin farther than this past a symbol is not that symbol's

HEADER = re.compile(r"sampler: thread=(\S+) base=0x([0-9a-fA-F]+) samples=(\d+) paused_fail=(\d+) window=(\d+)")
BIN = re.compile(r"sampler: (pc|lr)=0x([0-9a-fA-F]+) n=(\d+)")
CHAIN = re.compile(r"sampler: chain n=(\d+) (0x[0-9a-fA-F]+(?:\|0x[0-9a-fA-F]+)*)")
BIN_FIELD = re.compile(r" bin=(\d+)")
MODULE = re.compile(r"sampler: module base=0x([0-9a-fA-F]+)")
NM_LINE = re.compile(r"^([0-9a-fA-F]{8,16})\s+([A-Za-z])\s+(.+?)\s*$")


class ThreadData:
    def __init__(self):
        self.samples = 0
        self.paused_fail = 0
        self.windows = 0
        self.bin_bytes = 16  # (0149's logs have no bin= field: 16-byte bins)
        self.pc = collections.Counter()
        self.lr = collections.Counter()
        self.chains = collections.Counter()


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


def parse_log(lines, windows=None):
    """{thread name: ThreadData} (windows added up); the bins and chains of a window follow its header. `windows` = (first, last) keeps those windows of each thread (the header's window=)."""
    data = {}
    current = None
    for line in lines:
        m = HEADER.search(line)
        if m:
            number = int(m.group(5))
            if windows is not None and not (windows[0] <= number <= windows[1]):
                current = None
                continue
            current = data.setdefault(m.group(1), ThreadData())
            current.samples += int(m.group(3))
            current.paused_fail += int(m.group(4))
            current.windows += 1
            b = BIN_FIELD.search(line)
            if b:
                current.bin_bytes = int(b.group(1))
            continue
        if current is None:
            continue
        m = BIN.search(line)
        if m:
            (current.pc if m.group(1) == "pc" else current.lr)[int(m.group(2), 16)] += int(m.group(3))
            continue
        m = CHAIN.search(line)
        if m:
            current.chains[tuple(int(w, 16) for w in m.group(2).split("|"))] += int(m.group(1))
    return data


def parse_windows(text):
    """`A-B` or `A`: the windows to keep (1 or more, A <= B)."""
    m = re.fullmatch(r"(\d+)(?:-(\d+))?", text or "")
    if not m:
        raise ValueError("--windows wants A-B or A (window numbers from 1)")
    first = int(m.group(1))
    last = int(m.group(2)) if m.group(2) else first
    if first < 1 or last < first:
        raise ValueError("--windows wants A-B with 1 <= A <= B")
    return first, last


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


def is_call(word):
    """bl (0x94000000 | imm26) or blr (0xD63F0000 | Rn << 5)."""
    return (word & 0xFC000000) == 0x94000000 or (word & 0xFFFFFC1F) == 0xD63F0000


class Code:
    """The executable segments of an ELF, read by virtual address."""

    def __init__(self, segments):
        self.segments = segments  # [(vaddr, bytes)]
        self.size = sum(len(b) for _, b in segments)

    def word(self, vaddr):
        if vaddr % 4 != 0:
            return None
        for start, data in self.segments:
            if start <= vaddr and vaddr + 4 <= start + len(data):
                return struct.unpack_from("<I", data, vaddr - start)[0]
        return None


def load_code(blob):
    """The executable PT_LOAD segments of an aarch64 ELF64 (bytes)."""
    if len(blob) < 64 or blob[:4] != b"\x7fELF" or blob[4] != 2:
        raise ValueError("not an ELF64 file")
    phoff = struct.unpack_from("<Q", blob, 32)[0]
    phentsize, phnum = struct.unpack_from("<HH", blob, 54)
    segments = []
    for i in range(phnum):
        p_type, p_flags, p_offset, p_vaddr, _paddr, p_filesz, _memsz, _align = struct.unpack_from("<IIQQQQQQ", blob, phoff + i * phentsize)
        if p_type == 1 and p_flags & 1 and p_filesz:
            segments.append((p_vaddr, blob[p_offset:p_offset + p_filesz]))
    if not segments:
        raise ValueError("the ELF has no executable segment")
    return Code(segments)


def _hits(code, offset, width):
    """True when the bin that starts at `offset` (a link register in [offset, offset + width)) follows a call: one of the words that could precede it is a bl or blr."""
    for k in range(max(width // 4, 1)):
        w = code.word(offset - 4 + 4 * k)
        if w is not None and is_call(w):
            return True
    return False


def find_base(bins, code, bin_bytes, limit=300):
    """(base, score, runner_up): the page-aligned base at which the most link-register samples are after a call. `bins` is {bin start address: count}. A wrong base scores about the
    chance that a word is a call (a third with 16-byte bins); the right one scores 1.0. (None, 0.0, 0.0) when there is no candidate."""
    top = sorted(bins.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    total = sum(n for _, n in top)
    if not top or not total:
        return None, 0.0, 0.0
    a0 = top[0][0]
    scores = []
    for start, data in code.segments:
        first = start + ((a0 - start) % 4096)
        for offset in range(first, start + len(data) + 4096, 4096):
            base = a0 - offset
            if base < 0 or not _hits(code, offset, bin_bytes):
                continue
            hit = 0
            missed = 0
            for address, n in top:
                if _hits(code, address - base, bin_bytes):
                    hit += n
                else:
                    missed += n
                    if missed > total * 0.5:
                        break
            scores.append((hit / total, base))
    if not scores:
        return None, 0.0, 0.0
    scores.sort(key=lambda s: (-s[0], s[1]))
    runner = scores[1][0] if len(scores) > 1 else 0.0
    return scores[0][1], scores[0][0], runner


def rebase(data, base):
    """The same data with `base` taken from every address (one below it becomes 0)."""
    def off(a):
        return a - base if a >= base else 0

    out = {}
    for name, d in data.items():
        n = ThreadData()
        n.samples, n.paused_fail, n.windows, n.bin_bytes = d.samples, d.paused_fail, d.windows, d.bin_bytes
        for a, c in d.pc.items():
            n.pc[off(a)] += c
        for a, c in d.lr.items():
            n.lr[off(a)] += c
        for chain, c in d.chains.items():
            n.chains[tuple(off(a) for a in chain)] += c
        out[name] = n
    return out


def _frames(chain, syms):
    """The functions of a chain, the pc's first: the pc as it is, the others by their call site (the return address less 4)."""
    return [lookup(syms, chain[0])] + [lookup(syms, a - 4) if a >= 4 else "?" for a in chain[1:]]


def chains_report(data, syms, top=10, base=0):
    text = ""
    for name in sorted(data):
        d = data[name]
        total = sum(d.chains.values())
        if not total:
            continue
        text += "== %s: chains=%d samples with a chain (%d distinct)\n" % (name, total, len(d.chains))
        for chain, n in sorted(d.chains.items(), key=lambda kv: (-kv[1], kv[0]))[:top]:
            text += "  %5.1f%% %8d  %s\n" % (100.0 * n / total, n, " < ".join(_frames(chain, syms)))
    return text


def callers_of(d, syms, name, ours):
    """[(caller, samples, percent)] for the chains of one thread that hold `name`: the first frame above it whose function matches the regex `ours`
    ("(no frame of ours above it)" when none does); percent of the chains that hold `name`, the busiest first."""
    pattern = re.compile(ours)
    counts = collections.Counter()
    total = 0
    for chain, n in d.chains.items():
        frames = _frames(chain, syms)
        at = next((i for i, f in enumerate(frames) if f == name or f.split("(")[0] == name), None)
        if at is None:
            continue
        total += n
        caller = next((f for f in frames[at + 1:] if pattern.search(f)), "(no frame of ours above it)")
        counts[caller] += n
    return [(c, n, 100.0 * n / total) for c, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log", help="the console log, or - for the standard input")
    ap.add_argument("--nm", required=True, help="the output of nm -C -n --defined-only on the runner's ELF")
    ap.add_argument("--top", type=int, default=25, help="functions listed per table (default 25)")
    ap.add_argument("--thread", help="only this thread (its name, e.g. mh4n-render)")
    ap.add_argument("--base", help="auto (needs --elf) or 0x<address>: the module's base to take from the log's addresses (a log of 0149 printed base=0x0)")
    ap.add_argument("--elf", help="the runner's ELF (its executable segment is read for --base auto)")
    ap.add_argument("--windows", help="A-B: only the windows A to B of each thread")
    ap.add_argument("--chains", type=int, default=10, help="chains listed per thread (default 10; 0: none)")
    ap.add_argument("--callers", help="a function name: the table of its callers, the first frame above it that is ours")
    ap.add_argument("--ours", default="mh4n", help="a regular expression for the symbols that are ours (default mh4n)")
    args = ap.parse_args(argv)
    try:
        windows = parse_windows(args.windows) if args.windows else None
    except ValueError as e:
        sys.stderr.write("%s\n" % e)
        return 2
    if args.log == "-":
        log = sys.stdin.read().splitlines()
    else:
        with open(args.log, encoding="utf-8", errors="replace") as f:
            log = f.read().splitlines()
    with open(args.nm, encoding="utf-8", errors="replace") as f:
        syms = parse_nm(f.read().splitlines())
    data = parse_log(log, windows)
    out = sys.stdout
    if hasattr(out, "reconfigure"):
        out.reconfigure(encoding="utf-8")
    if args.base:
        if args.base == "auto":
            if not args.elf:
                sys.stderr.write("--base auto needs --elf\n")
                return 2
            with open(args.elf, "rb") as f:
                code = load_code(f.read())
            bins = collections.Counter()
            width = 16
            for d in data.values():
                width = d.bin_bytes
                for a, c in d.lr.items():
                    bins[a] += c
            base, score, runner = find_base(bins, code, width)
            if base is None or score < 0.9:
                sys.stderr.write("no base found: the best candidate has %.0f%% of the link-register bins after a call (a wrong base has about a third)\n" % (100 * score))
                return 2
            out.write("base auto: 0x%x (%.0f%% of the link-register samples are after a bl or blr there; the next best base %.0f%%)\n" % (base, 100 * score, 100 * runner))
        else:
            try:
                base = int(args.base, 16)
            except ValueError:
                sys.stderr.write("--base wants auto or 0x<address>\n")
                return 2
            out.write("base: 0x%x\n" % base)
        data = rebase(data, base)
    out.write(report(data, syms, top=args.top, only=args.thread))
    if args.chains > 0:
        out.write(chains_report({k: v for k, v in data.items() if args.thread in (None, k)}, syms, top=args.chains))
    if args.callers:
        for name in sorted(data):
            if args.thread not in (None, name):
                continue
            rows = callers_of(data[name], syms, args.callers, args.ours)
            if rows:
                out.write("== %s: callers of %s (first frame above it that matches %r)\n" % (name, args.callers, args.ours))
                for caller, n, pct in rows[: args.top]:
                    out.write("  %5.1f%% %8d  %s\n" % (pct, n, caller))
            else:
                out.write("== %s: no chain holds %s\n" % (name, args.callers))
    return 0


if __name__ == "__main__":
    sys.exit(main())
