#include "arena_logic.h"

#include <stdlib.h>
#include <string.h>

#define KIB UINT64_C(1024)
#define MIB (1024 * KIB)

typedef struct {
    const char *name;
    uint32_t vaddr;
    uint64_t full_size; /* bytes at the full size */
    int scalable;       /* shrinks with the backing */
} RegionSpec;

/* native/include/mh4n/memory.h. The kernel's heap is [0x08000000, 0x10000000) and the linear heap
 * of kernel versions 0x22C and later starts at 0x30000000: both are capped here to what a 384 MiB
 * backing can carry (G1 needs ~130-200 MiB, ADR-003). */
static const RegionSpec kSpecs[] = {
    {"image", 0x00100000u, 32 * MIB, 1},
    {"heap", 0x08000000u, 128 * MIB, 1},
    {"linear", 0x30000000u, 160 * MIB, 1},
    {"vram", 0x1F000000u, 6 * MIB, 0},
    {"dsp", 0x1FF00000u, 512 * KIB, 0},
    {"top", 0x3FFF0000u, 64 * KIB, 0},
};
#define SPEC_COUNT (sizeof kSpecs / sizeof kSpecs[0])

int arena_layout_init(ArenaLayout *layout, uint64_t backing_bytes)
{
    memset(layout, 0, sizeof *layout);
    if (backing_bytes < 16 * MIB || backing_bytes % ARENA_PAGE != 0)
        return -1;

    uint64_t fixed = 0, scalable = 0;
    for (size_t i = 0; i < SPEC_COUNT; i++) {
        if (kSpecs[i].scalable)
            scalable += kSpecs[i].full_size;
        else
            fixed += kSpecs[i].full_size;
    }
    const uint64_t budget = backing_bytes - fixed;

    uint64_t offset = 0;
    for (size_t i = 0; i < SPEC_COUNT; i++) {
        uint64_t size = kSpecs[i].full_size;
        if (kSpecs[i].scalable && budget < scalable) {
            size = size * budget / scalable;
            size -= size % ARENA_PAGE;
        }
        ArenaRegion *region = &layout->regions[layout->count++];
        region->name = kSpecs[i].name;
        region->vaddr = kSpecs[i].vaddr;
        region->size = (uint32_t)size;
        region->backing_off = offset;
        offset += size;
    }
    layout->backing_bytes = backing_bytes;
    layout->used_bytes = offset;
    return 0;
}

const ArenaRegion *arena_region_find(const ArenaLayout *layout, uint32_t vaddr)
{
    for (unsigned i = 0; i < layout->count; i++) {
        const ArenaRegion *region = &layout->regions[i];
        if (vaddr >= region->vaddr && (uint64_t)vaddr - region->vaddr < region->size)
            return region;
    }
    return NULL;
}

int arena_offset(const ArenaLayout *layout, uint32_t vaddr, uint32_t size, uint64_t *backing_off)
{
    if (size == 0 || vaddr % ARENA_PAGE != 0 || size % ARENA_PAGE != 0)
        return -1;
    const ArenaRegion *region = arena_region_find(layout, vaddr);
    if (!region || (uint64_t)vaddr + size > (uint64_t)region->vaddr + region->size)
        return -1;
    if (backing_off)
        *backing_off = region->backing_off + (vaddr - region->vaddr);
    return 0;
}

int64_t arena_vaddr_of_backing_page(const ArenaLayout *layout, uint64_t page)
{
    const uint64_t byte = page * ARENA_PAGE;
    for (unsigned i = 0; i < layout->count; i++) {
        const ArenaRegion *region = &layout->regions[i];
        if (byte >= region->backing_off && byte - region->backing_off < region->size)
            return (int64_t)region->vaddr + (int64_t)(byte - region->backing_off);
    }
    return -1;
}

void arena_rng_seed(ArenaRng *rng, uint64_t seed)
{
    rng->state = seed;
}

uint64_t arena_rng_next(ArenaRng *rng)
{
    uint64_t z = (rng->state += UINT64_C(0x9E3779B97F4A7C15));
    z = (z ^ (z >> 30)) * UINT64_C(0xBF58476D1CE4E5B9);
    z = (z ^ (z >> 27)) * UINT64_C(0x94D049BB133111EB);
    return z ^ (z >> 31);
}

uint64_t arena_rng_below(ArenaRng *rng, uint64_t bound)
{
    return arena_rng_next(rng) % bound; /* the bias is irrelevant for a stress sequence */
}

void arena_plan_op(ArenaRng *rng, const ArenaLayout *layout, uint64_t committed_pages, ArenaOp *op)
{
    const uint64_t total_pages = layout->used_bytes / ARENA_PAGE;
    uint64_t pick = arena_rng_below(rng, total_pages);
    const ArenaRegion *region = &layout->regions[layout->count - 1];
    for (unsigned i = 0; i < layout->count; i++) {
        const uint64_t pages = layout->regions[i].size / ARENA_PAGE;
        if (pick < pages) {
            region = &layout->regions[i];
            break;
        }
        pick -= pages;
    }

    const uint64_t region_pages = region->size / ARENA_PAGE;
    const uint64_t exponent = arena_rng_below(rng, 12); /* 1 .. 2048 pages: 4 KiB .. 8 MiB */
    uint64_t pages = 1 + arena_rng_below(rng, UINT64_C(1) << exponent);
    if (pages > region_pages)
        pages = region_pages;
    const uint64_t start = arena_rng_below(rng, region_pages - pages + 1);

    const unsigned commit_percent = committed_pages * 100 > total_pages * 60 ? 20 : 50;
    op->commit = arena_rng_below(rng, 100) < commit_percent;
    op->vaddr = region->vaddr + (uint32_t)(start * ARENA_PAGE);
    op->size = (uint32_t)(pages * ARENA_PAGE);
}

static int compare_u32(const void *a, const void *b)
{
    const uint32_t x = *(const uint32_t *)a, y = *(const uint32_t *)b;
    return (x > y) - (x < y);
}

void arena_stats(uint32_t *values, size_t n, ArenaStats *out)
{
    memset(out, 0, sizeof *out);
    if (n == 0)
        return;
    qsort(values, n, sizeof values[0], compare_u32);
    out->n = n;
    out->min = values[0];
    out->median = values[n / 2];
    out->p99 = values[(n * 99 + 99) / 100 - 1];
    out->max = values[n - 1];
    for (size_t i = 0; i < n; i++)
        out->sum += values[i];
}

int arena_init(Arena *arena, uint64_t backing_bytes, ArenaBackend backend, uint8_t *backing, uint8_t *state)
{
    memset(arena, 0, sizeof *arena);
    if (arena_layout_init(&arena->layout, backing_bytes) != 0)
        return -1;
    arena->backend = backend;
    arena->backing = backing;
    arena->state = state;
    return 0;
}

int arena_next_run(const uint8_t *state, uint64_t first, uint64_t end, uint8_t want, uint64_t *start,
                   uint64_t *len)
{
    uint64_t p = first;
    while (p < end && state[p] != want)
        p++;
    if (p == end)
        return 0;
    uint64_t q = p;
    while (q < end && state[q] == want)
        q++;
    *start = p;
    *len = q - p;
    return 1;
}

static void note_failure(Arena *arena, uint32_t rc)
{
    if (arena->failures++ == 0)
        arena->first_failure = rc;
}

uint32_t arena_commit(Arena *arena, uint32_t vaddr, uint32_t size, ArenaRun *new_runs, size_t cap,
                      size_t *new_count)
{
    uint64_t off;
    if (new_count)
        *new_count = 0;
    if (arena_offset(&arena->layout, vaddr, size, &off) != 0)
        return ARENA_BAD_ARGS;

    const uint64_t first = off / ARENA_PAGE, end = first + size / ARENA_PAGE;
    uint64_t start, len, from = first;
    while (arena_next_run(arena->state, from, end, 0, &start, &len)) {
        const uint32_t run_vaddr = vaddr + (uint32_t)((start - first) * ARENA_PAGE);
        arena->map_calls++;
        const uint32_t rc =
            arena->backend.map(arena->backend.ctx, run_vaddr, start * ARENA_PAGE, len * ARENA_PAGE);
        if (rc != 0) {
            note_failure(arena, rc);
            return rc;
        }
        memset(arena->state + start, 1, (size_t)len);
        arena->committed_pages += len;
        if (arena->committed_pages > arena->peak_committed_pages)
            arena->peak_committed_pages = arena->committed_pages;
        if (new_count) {
            if (*new_count < cap && new_runs) {
                new_runs[*new_count].vaddr = run_vaddr;
                new_runs[*new_count].size = (uint32_t)(len * ARENA_PAGE);
            }
            (*new_count)++;
        }
        from = start + len;
    }
    return 0;
}

uint32_t arena_decommit(Arena *arena, uint32_t vaddr, uint32_t size)
{
    uint64_t off;
    if (arena_offset(&arena->layout, vaddr, size, &off) != 0)
        return ARENA_BAD_ARGS;

    const uint64_t first = off / ARENA_PAGE, end = first + size / ARENA_PAGE;
    uint64_t start, len, from = first;
    while (arena_next_run(arena->state, from, end, 1, &start, &len)) {
        const uint32_t run_vaddr = vaddr + (uint32_t)((start - first) * ARENA_PAGE);
        arena->unmap_calls++;
        const uint32_t rc =
            arena->backend.unmap(arena->backend.ctx, run_vaddr, start * ARENA_PAGE, len * ARENA_PAGE);
        if (rc != 0) {
            note_failure(arena, rc);
            return rc;
        }
        if (arena->backing)
            memset(arena->backing + start * ARENA_PAGE, 0, (size_t)(len * ARENA_PAGE));
        memset(arena->state + start, 0, (size_t)len);
        arena->committed_pages -= len;
        from = start + len;
    }
    return 0;
}

size_t arena_count_runs(const Arena *arena)
{
    size_t runs = 0;
    for (unsigned i = 0; i < arena->layout.count; i++) {
        const ArenaRegion *region = &arena->layout.regions[i];
        const uint64_t first = region->backing_off / ARENA_PAGE, end = first + region->size / ARENA_PAGE;
        uint64_t start, len, from = first;
        while (arena_next_run(arena->state, from, end, 1, &start, &len)) {
            runs++;
            from = start + len;
        }
    }
    return runs;
}
