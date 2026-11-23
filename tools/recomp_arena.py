"""Give the recompiled code guest memory through Dekopon's fastmem arena (ADR-003 M1, S3-02).

Edits a copy of the recomp runtime (argv[1]): upstream's tools/recomp/runtime (MH4UltimateDC
68251476) with patches/0004's recomp.h, as g06_hybrid.sh stages it. `git diff` in that copy is
runtime/dekopon/patches/0008-recomp-arena.patch, which g06_hybrid.sh applies after 0004.
tools/recomp_stats.py (patches/0003) goes on top of both.

With RC_PAGED on Switch (RC_ARENA), a memory access checks one byte of the map of mirrored pages
and reaches guest address A at arena + A. Pages without a mirror and accesses crossing a page take
the page table path of 0004's RC_PAGED, out of line, and then the runtime's slow path. The arena
and the map come from the host in two new RCtx fields (port 0002, from Dekopon's patches/0007).
Without RC_ARENA (other platforms, or -DRC_NO_ARENA) the accessors are 0004's.

The generated code needs no new emission: it already redefines RC_PAGES as rc_pages, the copy
RC_ENTRY takes, and here that copy becomes the arena and its map instead of the page table.

usage: python3 recomp_arena.py <runtime copy> && git -C <copy> diff > 0008-recomp-arena.patch
"""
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


FIELDS = (
    "    /* MH4 Genesis ADR-003 (M1), RC_ARENA builds: the host's fastmem arena, where guest\n"
    "       address A lives at arena + A when arena_pages[A >> 12] is nonzero, and that map of\n"
    "       mirrored pages, never NULL (all zeros without an arena). Other builds ignore them. */\n"
    "    u8 *arena;\n"
    "    const u8 *arena_pages;\n"
)

ARENA = r'''/* MH4 Genesis ADR-003 (M1): guest memory through the host's fastmem arena. Dekopon mirrors
 * every page of ordinary guest RAM at arena + its guest address, and arena_pages[page] is nonzero
 * while that mirror is exactly the memory the page table points to. The pages the GPU caches, I/O,
 * unmapped pages and memory Dekopon doesn't alias have no mirror; they, and accesses that cross a
 * page, take RC_PAGED's page table path out of line (rc_arena_miss_*) and then the runtime's slow
 * path. A byte per page and not a bit: testing a byte is the same shift, load and branch as the
 * page table's pointer test, a bit two instructions more, at 1.6 million access sites in the game
 * (S3-02). The load no longer waits for the page table: its address is arena + A. The map only
 * changes on the emulation thread, which is the one running this code. */
#if defined(__SWITCH__) && !defined(RC_NO_ARENA)
#define RC_ARENA 1
#endif
#ifdef RC_ARENA
typedef struct RMem { u8 *arena; const u8 *pages; } RMem;
RC_INLINE RMem rc_mem(const RCtx *ctx) {
    RMem m;
    m.arena = ctx->arena;
    m.pages = ctx->arena_pages;
    return m;
}
#ifndef RC_PAGES
#define RC_PAGES rc_mem(ctx)
#endif
#define RC_MIRRORED(m, a) ((m).pages[(u32)(a) >> 12])
#define RC_ARENA_HIT(m, a, n) RC_LIKELY(RC_MIRRORED(m, a) && ((u32)(a) & 0xFFF) <= 0x1000u - (n))
static RC_COLD __attribute__((noinline, unused)) u32 rc_arena_miss_read(RCtx *ctx, u32 a, u32 n) {
    u8 *const p = ctx->pages[a >> 12];
    if (p && (a & 0xFFF) <= 0x1000u - n) {
        const u8 *const q = p + (a & 0xFFF);
        if (n == 4) { u32 v; memcpy(&v, q, 4); return v; }
        if (n == 2) { u16 v; memcpy(&v, q, 2); return v; }
        return *q;
    }
    return rc_slow_read(ctx, a, n);
}
static RC_COLD __attribute__((noinline, unused)) void rc_arena_miss_write(RCtx *ctx, u32 a, u32 v,
                                                                         u32 n) {
    u8 *const p = ctx->pages[a >> 12];
    if (p && (a & 0xFFF) <= 0x1000u - n) {
        u8 *const q = p + (a & 0xFFF);
        if (n == 4) { memcpy(q, &v, 4); return; }
        if (n == 2) { u16 h = (u16)v; memcpy(q, &h, 2); return; }
        *q = (u8)v;
        return;
    }
    rc_slow_write(ctx, a, v, n);
}
RC_INLINE u32 rc_rd32p(RCtx *ctx, RMem m, u32 a) {
    if (RC_ARENA_HIT(m, a, 4)) { u32 v; memcpy(&v, m.arena + a, 4); return v; }
    return rc_arena_miss_read(ctx, a, 4);
}
RC_INLINE u32 rc_rd16p(RCtx *ctx, RMem m, u32 a) {
    if (RC_ARENA_HIT(m, a, 2)) { u16 v; memcpy(&v, m.arena + a, 2); return v; }
    return rc_arena_miss_read(ctx, a, 2);
}
RC_INLINE u32 rc_rd8p(RCtx *ctx, RMem m, u32 a) {
    if (RC_LIKELY(RC_MIRRORED(m, a))) return m.arena[a];
    return rc_arena_miss_read(ctx, a, 1);
}
RC_INLINE void rc_wr32p(RCtx *ctx, RMem m, u32 a, u32 v) {
    if (RC_ARENA_HIT(m, a, 4)) { memcpy(m.arena + a, &v, 4); return; }
    rc_arena_miss_write(ctx, a, v, 4);
}
RC_INLINE void rc_wr16p(RCtx *ctx, RMem m, u32 a, u32 v) {
    if (RC_ARENA_HIT(m, a, 2)) { u16 h = (u16)v; memcpy(m.arena + a, &h, 2); return; }
    rc_arena_miss_write(ctx, a, v, 2);
}
RC_INLINE void rc_wr8p(RCtx *ctx, RMem m, u32 a, u32 v) {
    if (RC_LIKELY(RC_MIRRORED(m, a))) { m.arena[a] = (u8)v; return; }
    rc_arena_miss_write(ctx, a, v, 1);
}
#else
'''

PAGED_START = "/* The page table: ctx->pages, or the copy that generated functions take on entry (RC_ENTRY,\n"
MACROS = "#define rd32(ctx, a) rc_rd32p((ctx), RC_PAGES, (a))\n"

ENTRY = ("#ifdef RC_PAGED\n"
         "/* rc_pages: the function's copy of the page table pointer (see RC_PAGES) */\n"
         "#define RC_ENTRY() u8 **const rc_pages = ctx->pages;")


def recomp_h(s):
    s = once(s, "                                into it (see RC_FALL_EXPECT); 0 = use LR */\n} RCtx;\n",
             "                                into it (see RC_FALL_EXPECT); 0 = use LR */\n" + FIELDS +
             "} RCtx;\n")
    s = once(s, PAGED_START, ARENA + PAGED_START)
    s = once(s, MACROS, "#endif /* RC_ARENA */\n" + MACROS)
    return once(s, ENTRY,
                "#ifdef RC_ARENA\n"
                "/* rc_pages: the function's copy of the arena and its page map (see RC_PAGES) */\n"
                "#define RC_ENTRY() const RMem rc_pages = rc_mem(ctx); (void)rc_pages; \\\n"
                "    u32 rc_entry_lr = ctx->r[14]; \\\n"
                "    if (ctx->expect_next) { rc_entry_lr = ctx->expect_next; ctx->expect_next = 0; }\n"
                "#elif defined(RC_PAGED)\n"
                "/* rc_pages: the function's copy of the page table pointer (see RC_PAGES) */\n"
                "#define RC_ENTRY() u8 **const rc_pages = ctx->pages;")


edit("recomp.h", recomp_h)
print("recomp arena applied")
