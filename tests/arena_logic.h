#ifndef MH4G_ARENA_LOGIC_H
#define MH4G_ARENA_LOGIC_H

/* S6-06: the pure logic of the flat-window arena (no libnx), so it also runs on the PC.
 *
 * It implements native's memory contract (native/src/memory/host.h at 4115c4ec) on top of a
 * backend that only knows two calls: map a backing range at a window offset, and unmap it.
 * On the Switch the backend is svcMapProcessMemory / svcUnmapProcessMemory over an AliasCodeData
 * backing (tests/arena_probe.c); on the PC it is a fake that checks the same rules the kernel does
 * (tests/arena_logic_test.c).
 *
 * The backing offset of a guest page is a FIXED function of its address (ArenaLayout), so no
 * allocator is needed: every guest region owns a slice of the backing. */

#include <stddef.h>
#include <stdint.h>

#define ARENA_PAGE 0x1000u
#define ARENA_WINDOW_BYTES (UINT64_C(0x100000000) + UINT64_C(0x10000)) /* kAddressSpaceSize + kGuardSize */
#define ARENA_MANAGED_END 0x40000000u                                  /* kManagedEnd */
#define ARENA_MAX_REGIONS 8
#define ARENA_BAD_ARGS UINT32_MAX /* returned instead of a kernel result when the arguments are invalid */

typedef struct {
    const char *name;
    uint32_t vaddr;       /* guest address of the first page */
    uint32_t size;        /* bytes, a multiple of ARENA_PAGE */
    uint64_t backing_off; /* offset of the first page inside the backing */
} ArenaRegion;

typedef struct {
    ArenaRegion regions[ARENA_MAX_REGIONS];
    unsigned count;
    uint64_t backing_bytes; /* what the caller offered */
    uint64_t used_bytes;    /* sum of the region sizes: the part of the backing that is addressable */
} ArenaLayout;

/* Lays out native's regions (memory.h: image, heap, new-kernel linear heap, VRAM, DSP RAM, plus
 * the top 64 KiB of the managed range) inside `backing_bytes`. The three big regions shrink in
 * proportion when the backing is smaller than their full size. 0 on success, -1 if the backing is
 * under 16 MiB or not page aligned. */
int arena_layout_init(ArenaLayout *layout, uint64_t backing_bytes);

/* The region that contains `vaddr`, or NULL. */
const ArenaRegion *arena_region_find(const ArenaLayout *layout, uint32_t vaddr);

/* Backing offset of [vaddr, vaddr + size). 0 on success; -1 when the range is empty, unaligned,
 * or does not lie inside one region (the offset is only contiguous inside a region). */
int arena_offset(const ArenaLayout *layout, uint32_t vaddr, uint32_t size, uint64_t *backing_off);

/* The inverse of arena_offset for one page: the guest address stored at backing page `page`, or -1. */
int64_t arena_vaddr_of_backing_page(const ArenaLayout *layout, uint64_t page);

/* ---- deterministic random numbers (splitmix64) ---- */

typedef struct {
    uint64_t state;
} ArenaRng;

void arena_rng_seed(ArenaRng *rng, uint64_t seed);
uint64_t arena_rng_next(ArenaRng *rng);
uint64_t arena_rng_below(ArenaRng *rng, uint64_t bound); /* bound > 0 */

/* ---- the operation sequence of test 1 ---- */

typedef struct {
    int commit; /* 1 Commit, 0 Decommit */
    uint32_t vaddr;
    uint32_t size;
} ArenaOp;

/* Picks a region weighted by size, a length of 4 KiB to 8 MiB (log-uniform, clipped to the
 * region) and a page-aligned start. Commit is 50 % of the draws, or 20 % while more than 60 % of
 * the addressable backing is committed. */
void arena_plan_op(ArenaRng *rng, const ArenaLayout *layout, uint64_t committed_pages, ArenaOp *op);

/* ---- latency statistics ---- */

typedef struct {
    uint32_t min, median, p99, max;
    uint64_t sum;
    size_t n;
} ArenaStats;

/* Sorts `values` in place. n = 0 gives zeros. */
void arena_stats(uint32_t *values, size_t n, ArenaStats *out);

/* ---- the arena ---- */

typedef struct {
    /* 0 on success, otherwise the kernel result (Switch) or a fake's error. */
    uint32_t (*map)(void *ctx, uint64_t window_off, uint64_t backing_off, uint64_t size);
    uint32_t (*unmap)(void *ctx, uint64_t window_off, uint64_t backing_off, uint64_t size);
    void *ctx;
} ArenaBackend;

typedef struct {
    uint32_t vaddr;
    uint32_t size;
} ArenaRun;

typedef struct {
    ArenaLayout layout;
    ArenaBackend backend;
    uint8_t *backing;  /* writable view of the backing, used to zero it on Decommit; may be NULL */
    uint8_t *state;    /* one byte per backing page: 1 committed */
    uint64_t committed_pages;
    uint64_t peak_committed_pages;
    uint64_t map_calls, unmap_calls;
    uint64_t failures;      /* backend calls that failed */
    uint32_t first_failure; /* the first failing result, 0 if none */
} Arena;

/* `state` must hold backing_bytes / ARENA_PAGE zeroed bytes. */
int arena_init(Arena *arena, uint64_t backing_bytes, ArenaBackend backend, uint8_t *backing, uint8_t *state);

/* Commits every page of [vaddr, vaddr + size) that is not committed yet, one backend call per
 * contiguous run. The new runs are written to `new_runs` (up to `cap`) and counted in `*new_count`
 * (may be NULL; the count can exceed `cap`). Pages already committed are left alone. Returns 0 or
 * the first failing result (pages committed before it stay committed); ARENA_BAD_ARGS for an
 * invalid range. */
uint32_t arena_commit(Arena *arena, uint32_t vaddr, uint32_t size, ArenaRun *new_runs, size_t cap,
                      size_t *new_count);

/* Unmaps every committed page of the range, one call per contiguous run, then zeroes its backing
 * so that a later Commit reads zero. Same return convention. */
uint32_t arena_decommit(Arena *arena, uint32_t vaddr, uint32_t size);

/* Number of maximal committed runs (the blocks the kernel has to track), per region. */
size_t arena_count_runs(const Arena *arena);

/* Run enumeration used by Commit/Decommit, exposed for tests: the first run of pages in
 * [first, end) whose state equals `want`. Returns 1 and sets *start and *len, or 0. */
int arena_next_run(const uint8_t *state, uint64_t first, uint64_t end, uint8_t want, uint64_t *start,
                   uint64_t *len);

#endif
