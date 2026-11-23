"""Add MH4 Genesis S2-12 event counters to a copy of the recomp runtime (argv[1]): upstream's
tools/recomp/runtime (MH4UltimateDC 68251476) with patches/0004's recomp.h, as g06_hybrid.sh
stages it. `git diff` in that copy is patches/0003-recomp-runtime-stats.patch. Everything is under
RC_CALL_COUNTS, upstream's switch for diagnostic code libraries.

S2-25 moved it to tools/ and onto 0004's recomp.h, whose paged memory accessors are
rc_rd32p/rc_wr32p (with the function's local page table pointer) instead of rd32/wr32.
S3-02: the copy also has patches/0008 (tools/recomp_arena.py), whose RC_ARENA accessors take the
arena and its page map (RMem) instead; both sets count. RC_STAT_SLOW_* still count only the
runtime's slow path, not the accesses the arena misses and the page table serves."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, fn):
    path = root / rel
    text = path.read_text()
    new = fn(text)
    assert new != text, rel
    path.write_text(new)


def once(text, old, new):
    assert text.count(old) == 1, (old, text.count(old))
    return text.replace(old, new)


STATS = (
    "/* MH4 Genesis S2-12: event counters for a diagnostic build only (-DRC_CALL_COUNTS), read by\n"
    " * the host through rc_stat_counts() (rc_dll.c). Memory counts every rd/wr call (fast or slow);\n"
    " * icall every inline-cached indirect call, ic_miss the ones that had to look the target up;\n"
    " * lookup the uncached indirect calls (rc_call); vfp the VFP arithmetic, compare and conversion\n"
    " * helpers (S2-13; integer to float conversions are inline and not counted); fpscr the guest's\n"
    " * VMSRs that change the host FPU's rounding or flush mode. */\n"
    "#ifdef RC_CALL_COUNTS\n"
    "enum { RC_STAT_MEM, RC_STAT_SLOW_READ, RC_STAT_SLOW_WRITE, RC_STAT_ICALL, RC_STAT_IC_MISS,\n"
    "       RC_STAT_LOOKUP, RC_STAT_BUDGET, RC_STAT_SVC, RC_STAT_VFP, RC_STAT_FPSCR, RC_STAT_COUNT };\n"
    "extern u64 rc_stats[RC_STAT_COUNT];\n"
    "#define RC_STAT(k) (rc_stats[k]++)\n"
    "#else\n"
    "#define RC_STAT(k) ((void)0)\n"
    "#endif\n\n"
)


def recomp_h(s):
    s = once(s, "/* ── memory ──", STATS + "/* ── memory ──")
    for mem in ("u8 **p", "RMem m"):
        for head in (f"RC_INLINE u32 rc_rd32p(RCtx *ctx, {mem}, u32 a) {{\n",
                     f"RC_INLINE u32 rc_rd16p(RCtx *ctx, {mem}, u32 a) {{\n",
                     f"RC_INLINE u32 rc_rd8p(RCtx *ctx, {mem}, u32 a) {{\n",
                     f"RC_INLINE void rc_wr32p(RCtx *ctx, {mem}, u32 a, u32 v) {{\n",
                     f"RC_INLINE void rc_wr16p(RCtx *ctx, {mem}, u32 a, u32 v) {{\n",
                     f"RC_INLINE void rc_wr8p(RCtx *ctx, {mem}, u32 a, u32 v) {{\n"):
            s = once(s, head, head + "    RC_STAT(RC_STAT_MEM);\n")
    s = once(s, "#define RC_ICALL(t) do { static u32 ic_t_ = 1;",
             "#define RC_ICALL(t) do { RC_STAT(RC_STAT_ICALL); static u32 ic_t_ = 1;")
    # S2-13: VFP helpers (the two binary-operation macros cover vadd/vsub/vmul/vdiv).
    for head in ("    RC_INLINE u32 name(u32 fpscr, u32 a, u32 b) {", "    RC_INLINE u64 name(u32 fpscr, u64 a, u64 b) {"):
        line = s[s.index(head):s.index("\n", s.index(head)) + 1]
        s = once(s, line, line + "        RC_STAT(RC_STAT_VFP);" + " " * 58 + "\\\n")
    for head in ("RC_INLINE u32 vsqrt32(u32 fpscr, u32 a) {\n", "RC_INLINE u64 vsqrt64(u32 fpscr, u64 a) {\n",
                 "RC_INLINE u32 vcmp32(u32 fpscr, u32 a, u32 b) {\n",
                 "RC_INLINE u32 vcmp64(u32 fpscr, u64 a, u64 b) {\n",
                 "RC_INLINE u64 vcvt_f64_f32(u32 fpscr, u32 a) {\n",
                 "RC_INLINE u32 vcvt_f32_f64(u32 fpscr, u64 a) {\n",
                 "RC_INLINE u32 rc_f2s(double x, int rz) {\n", "RC_INLINE u32 rc_f2u(double x, int rz) {\n"):
        s = once(s, head, head + "    RC_STAT(RC_STAT_VFP);\n")
    return once(s, "    if ((old ^ ctx->fpscr) & (RC_RMODE | 0x01000000u)) rc_apply_fpscr(ctx->fpscr);\n",
                "    if ((old ^ ctx->fpscr) & (RC_RMODE | 0x01000000u)) {\n"
                "        RC_STAT(RC_STAT_FPSCR);\n        rc_apply_fpscr(ctx->fpscr);\n    }\n")


def rc_dll_c(s):
    s = once(s, "void rc_call(RCtx *ctx, u32 target) {\n",
             "void rc_call(RCtx *ctx, u32 target) {\n    RC_STAT(RC_STAT_LOOKUP);\n")
    s = once(s, "void rc_call_ic(RCtx *ctx, u32 target, u32 *ic_target, RFunc *ic_fn) {\n",
             "void rc_call_ic(RCtx *ctx, u32 target, u32 *ic_target, RFunc *ic_fn) {\n"
             "    RC_STAT(RC_STAT_IC_MISS);\n")
    for old, stat in (("{ host.svc(", "SVC"), ("{ host.budget(", "BUDGET"),
                      ("{ return host.slow_read(", "SLOW_READ"), ("{ host.slow_write(", "SLOW_WRITE")):
        s = once(s, old, "{ RC_STAT(RC_STAT_" + stat + "); " + old[2:])
    head = "static RCallCount *count_list;\n"
    return once(s, head, head +
                "u64 rc_stats[RC_STAT_COUNT];\n\n"
                "/* MH4 Genesis S2-12: the event counters in out[0..max); returns how many there are. */\n"
                "RC_EXPORT u32 rc_stat_counts(u64 *out, u32 max) {\n"
                "    for (u32 i = 0; i < RC_STAT_COUNT && i < max; i++) out[i] = rc_stats[i];\n"
                "    return RC_STAT_COUNT;\n"
                "}\n\n")


edit("recomp.h", recomp_h)
edit("rc_dll.c", rc_dll_c)
print("recomp runtime stats applied")
