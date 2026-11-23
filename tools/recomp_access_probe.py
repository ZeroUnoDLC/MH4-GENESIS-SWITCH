"""S3-02b experiment: extra page checks on every guest memory access of the recompiled code.

Edits a copy of the recomp runtime that already has patches/0004 and 0008 (argv[1]); `git diff`
in that copy is runtime/dekopon/patches/0009-recomp-access-probe.patch. tools/g06_hybrid.sh
`probe-runtime` stages that copy apart, and only PROBE builds use it: the production recomp.h
never contains this.

Each probe repeats the arena accessor's page check (shift, byte load, branch) through an asm
volatile, so the compiler must keep it. The branch is never taken, because the byte is the one the
real check has just read. RC_ACCESS_PROBE (1 or 2, from the MH4G_RC_PROBE CMake option) is the
number of probes per access: +3 or +6 instructions in the hot path, and the code they add. The
fixed-point A/B against the build without probes estimates what removing the checks, which ADR-003
stage 2 (M2) would do, could gain.

usage: python3 recomp_access_probe.py <runtime copy> && git -C <copy> diff > 0009-recomp-access-probe.patch
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])

PROBE = r'''/* MH4 Genesis S3-02b experiment (patches/0009): RC_ACCESS_PROBE more checks of the page's
 * byte on every access, kept by asm volatile, to measure what the checks cost in the game. */
#ifndef RC_ACCESS_PROBE
#define RC_ACCESS_PROBE 1
#endif
RC_INLINE u32 rc_probe_byte(const u8 *pages, u32 a) {
    u32 t;
    __asm__ volatile("lsr %w0, %w1, #12\n\tldrb %w0, [%2, %w0, uxtw]" : "=&r"(t) : "r"(a), "r"(pages));
    return t;
}
#if RC_ACCESS_PROBE >= 2
#define RC_PROBE(m, a) (rc_probe_byte((m).pages, (a)) && rc_probe_byte((m).pages, (a)))
#else
#define RC_PROBE(m, a) (rc_probe_byte((m).pages, (a)) != 0)
#endif
'''


def once(text, old, new):
    assert text.count(old) == 1, (old, text.count(old))
    return text.replace(old, new)


def recomp_h(s):
    hit = ("#define RC_ARENA_HIT(m, a, n) RC_LIKELY(RC_MIRRORED(m, a) && "
           "((u32)(a) & 0xFFF) <= 0x1000u - (n))\n")
    s = once(s, hit, PROBE + "#define RC_ARENA_HIT(m, a, n) RC_LIKELY(RC_MIRRORED(m, a) && "
             "RC_PROBE(m, a) && \\\n    ((u32)(a) & 0xFFF) <= 0x1000u - (n))\n")
    s = once(s, "    if (RC_LIKELY(RC_MIRRORED(m, a))) return m.arena[a];\n",
             "    if (RC_LIKELY(RC_MIRRORED(m, a) && RC_PROBE(m, a))) return m.arena[a];\n")
    return once(s, "    if (RC_LIKELY(RC_MIRRORED(m, a))) { m.arena[a] = (u8)v; return; }\n",
                "    if (RC_LIKELY(RC_MIRRORED(m, a) && RC_PROBE(m, a))) { m.arena[a] = (u8)v; return; }\n")


path = root / "recomp.h"
text = path.read_text()
path.write_text(recomp_h(text))
print("recomp access probe applied")
