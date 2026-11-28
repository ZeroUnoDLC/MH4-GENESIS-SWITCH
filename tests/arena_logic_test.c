/* S6-06: PC test of tests/arena_logic.c (offset map, run coalescing, the random sequence, the
 * statistics and Commit/Decommit against a fake backend that enforces the kernel's rules).
 * Nothing here touches Horizon: it says nothing about svcMapProcessMemory. */
#include "arena_logic.h"

#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int g_checks, g_failures;

#define CHECK(cond)                                                                          \
    do {                                                                                     \
        g_checks++;                                                                          \
        if (!(cond)) {                                                                       \
            g_failures++;                                                                    \
            printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);                           \
        }                                                                                    \
    } while (0)

#define MIB (UINT64_C(1) << 20)

/* ---- fake backend ---- */

#define WINDOW_PAGES ((uint32_t)(ARENA_MANAGED_END / ARENA_PAGE))

typedef struct {
    const ArenaLayout *layout;
    uint8_t *mapped;      /* per window page */
    int64_t *backing_of;  /* per window page: the backing page it shows */
    uint64_t fail_after;  /* map calls that succeed before one fails; UINT64_MAX never */
    uint64_t calls;
    uint64_t violations;
} Fake;

static uint32_t fake_map(void *ctx, uint64_t window_off, uint64_t backing_off, uint64_t size)
{
    Fake *fake = ctx;
    if (fake->calls++ >= fake->fail_after)
        return 0xFA01u;
    if (window_off % ARENA_PAGE || backing_off % ARENA_PAGE || size % ARENA_PAGE || size == 0 ||
        window_off + size > ARENA_MANAGED_END) {
        fake->violations++;
        return 0xCC01u;
    }
    for (uint64_t i = 0; i < size / ARENA_PAGE; i++) {
        const uint64_t wp = window_off / ARENA_PAGE + i;
        const uint64_t bp = backing_off / ARENA_PAGE + i;
        if (fake->mapped[wp] || arena_vaddr_of_backing_page(fake->layout, bp) != (int64_t)(wp * ARENA_PAGE)) {
            fake->violations++; /* kernel: InvalidState, or the fixed offset function broken */
            return 0xCC02u;
        }
    }
    for (uint64_t i = 0; i < size / ARENA_PAGE; i++) {
        fake->mapped[window_off / ARENA_PAGE + i] = 1;
        fake->backing_of[window_off / ARENA_PAGE + i] = (int64_t)(backing_off / ARENA_PAGE + i);
    }
    return 0;
}

static uint32_t fake_unmap(void *ctx, uint64_t window_off, uint64_t backing_off, uint64_t size)
{
    Fake *fake = ctx;
    if (window_off % ARENA_PAGE || size % ARENA_PAGE || size == 0 || window_off + size > ARENA_MANAGED_END) {
        fake->violations++;
        return 0xCC01u;
    }
    for (uint64_t i = 0; i < size / ARENA_PAGE; i++) {
        const uint64_t wp = window_off / ARENA_PAGE + i;
        if (!fake->mapped[wp] || fake->backing_of[wp] != (int64_t)(backing_off / ARENA_PAGE + i)) {
            fake->violations++;
            return 0xCC03u;
        }
    }
    for (uint64_t i = 0; i < size / ARENA_PAGE; i++)
        fake->mapped[window_off / ARENA_PAGE + i] = 0;
    return 0;
}

/* ---- tests ---- */

static void test_layout(void)
{
    const uint64_t sizes[] = {384 * MIB, 256 * MIB, 64 * MIB, 16 * MIB, 400 * MIB};
    for (size_t k = 0; k < sizeof sizes / sizeof sizes[0]; k++) {
        ArenaLayout layout;
        CHECK(arena_layout_init(&layout, sizes[k]) == 0);
        CHECK(layout.count == 6);
        uint64_t expect_off = 0;
        for (unsigned i = 0; i < layout.count; i++) {
            const ArenaRegion *r = &layout.regions[i];
            CHECK(r->backing_off == expect_off);
            CHECK(r->size >= ARENA_PAGE && r->size % ARENA_PAGE == 0 && r->vaddr % ARENA_PAGE == 0);
            CHECK((uint64_t)r->vaddr + r->size <= ARENA_MANAGED_END);
            expect_off += r->size;
            for (unsigned j = i + 1; j < layout.count; j++) {
                const ArenaRegion *s = &layout.regions[j];
                CHECK((uint64_t)r->vaddr + r->size <= s->vaddr || (uint64_t)s->vaddr + s->size <= r->vaddr);
            }
            /* offset function and its inverse agree on the first and last page. */
            uint64_t off;
            CHECK(arena_offset(&layout, r->vaddr, r->size, &off) == 0 && off == r->backing_off);
            CHECK(arena_vaddr_of_backing_page(&layout, r->backing_off / ARENA_PAGE) == (int64_t)r->vaddr);
            CHECK(arena_vaddr_of_backing_page(&layout, (r->backing_off + r->size) / ARENA_PAGE - 1) ==
                  (int64_t)r->vaddr + (int64_t)r->size - ARENA_PAGE);
        }
        CHECK(layout.used_bytes == expect_off && layout.used_bytes <= sizes[k]);
    }

    ArenaLayout layout;
    CHECK(arena_layout_init(&layout, 8 * MIB) == -1);
    CHECK(arena_layout_init(&layout, 64 * MIB + 1) == -1);

    CHECK(arena_layout_init(&layout, 384 * MIB) == 0);
    CHECK(layout.used_bytes == (32 + 128 + 160) * MIB + 6 * MIB + 512 * 1024 + 64 * 1024);
    uint64_t off;
    CHECK(arena_offset(&layout, 0x00100000u, ARENA_PAGE, &off) == 0 && off == 0);
    CHECK(arena_offset(&layout, 0x08000000u, ARENA_PAGE, &off) == 0 && off == 32 * MIB);
    CHECK(arena_offset(&layout, 0x08000000u + 0x1000u, ARENA_PAGE, &off) == 0 && off == 32 * MIB + 0x1000);
    CHECK(arena_offset(&layout, 0x3FFFFFFCu & ~0xFFFu, ARENA_PAGE, &off) == 0); /* the page of 0x3FFFFFFC */
    CHECK(arena_offset(&layout, 0x08000000u, 129 * MIB, &off) == -1);       /* crosses the region end */
    CHECK(arena_offset(&layout, 0x00100000u - ARENA_PAGE, ARENA_PAGE, &off) == -1);
    CHECK(arena_offset(&layout, 0x08000800u, ARENA_PAGE, &off) == -1);      /* unaligned */
    CHECK(arena_offset(&layout, 0x08000000u, 0, &off) == -1);
    CHECK(arena_offset(&layout, 0x40000000u, ARENA_PAGE, &off) == -1);      /* outside the managed range */
    CHECK(arena_vaddr_of_backing_page(&layout, layout.used_bytes / ARENA_PAGE) == -1);

    /* A smaller backing keeps the fixed regions and shrinks the three big ones. */
    CHECK(arena_layout_init(&layout, 64 * MIB) == 0);
    CHECK(layout.regions[3].size == 6 * MIB && layout.regions[4].size == 512 * 1024 &&
          layout.regions[5].size == 64 * 1024);
    CHECK(layout.regions[0].size < 32 * MIB && layout.used_bytes <= 64 * MIB);
}

static void test_rng_and_stats(void)
{
    ArenaRng rng;
    arena_rng_seed(&rng, 0);
    CHECK(arena_rng_next(&rng) == UINT64_C(0xE220A8397B1DCDAF)); /* splitmix64 reference values */
    CHECK(arena_rng_next(&rng) == UINT64_C(0x6E789E6AA1B965F4));
    CHECK(arena_rng_next(&rng) == UINT64_C(0x06C45D188009454F));

    ArenaRng a, b;
    arena_rng_seed(&a, 0x4D48344753ull);
    arena_rng_seed(&b, 0x4D48344753ull);
    int same = 1;
    for (int i = 0; i < 1000; i++)
        same &= arena_rng_next(&a) == arena_rng_next(&b);
    CHECK(same);

    uint32_t v[100];
    for (uint32_t i = 0; i < 100; i++)
        v[i] = 100 - i; /* 100 down to 1 */
    ArenaStats st;
    arena_stats(v, 100, &st);
    CHECK(st.min == 1 && st.max == 100 && st.median == 51 && st.p99 == 99 && st.sum == 5050 && st.n == 100);
    uint32_t one[1] = {7};
    arena_stats(one, 1, &st);
    CHECK(st.min == 7 && st.median == 7 && st.p99 == 7 && st.max == 7);
    arena_stats(one, 0, &st);
    CHECK(st.n == 0 && st.max == 0);
}

static void test_runs(void)
{
    ArenaRng rng;
    arena_rng_seed(&rng, 1234);
    for (int round = 0; round < 200; round++) {
        uint8_t state[97];
        for (size_t i = 0; i < sizeof state; i++)
            state[i] = arena_rng_below(&rng, 3) == 0;
        const uint64_t first = arena_rng_below(&rng, 40), end = first + arena_rng_below(&rng, 57) + 1;
        for (uint8_t want = 0; want <= 1; want++) {
            /* naive: maximal runs of `want` inside [first, end) */
            uint64_t naive = 0, covered = 0;
            for (uint64_t p = first; p < end; p++) {
                if (state[p] == want) {
                    covered++;
                    if (p == first || state[p - 1] != want)
                        naive++;
                }
            }
            uint64_t runs = 0, pages = 0, from = first, start, len;
            while (arena_next_run(state, from, end, want, &start, &len)) {
                CHECK(start >= from && len > 0 && start + len <= end);
                CHECK(start == first || state[start - 1] != want);
                runs++;
                pages += len;
                from = start + len;
            }
            CHECK(runs == naive && pages == covered);
        }
    }
}

static void test_commit_decommit(void)
{
    const uint64_t backing_bytes = 64 * MIB;
    ArenaLayout probe_layout;
    CHECK(arena_layout_init(&probe_layout, backing_bytes) == 0);

    uint8_t *backing = calloc(1, backing_bytes);
    uint8_t *state = calloc(1, backing_bytes / ARENA_PAGE);
    uint8_t *model = calloc(1, backing_bytes / ARENA_PAGE);
    Fake fake = {&probe_layout, calloc(WINDOW_PAGES, 1), calloc(WINDOW_PAGES, sizeof(int64_t)), UINT64_MAX, 0, 0};
    CHECK(backing && state && model && fake.mapped && fake.backing_of);

    Arena arena;
    ArenaBackend backend = {fake_map, fake_unmap, &fake};
    CHECK(arena_init(&arena, backing_bytes, backend, backing, state) == 0);
    CHECK(memcmp(&arena.layout, &probe_layout, sizeof probe_layout) == 0);

    /* A direct, readable case first: commit a range with a hole and check the coalescing. */
    CHECK(arena_commit(&arena, 0x08000000u + 4 * ARENA_PAGE, ARENA_PAGE, NULL, 0, NULL) == 0);
    ArenaRun runs[16];
    size_t count = 0;
    CHECK(arena_commit(&arena, 0x08000000u, 10 * ARENA_PAGE, runs, 16, &count) == 0);
    CHECK(count == 2 && runs[0].vaddr == 0x08000000u && runs[0].size == 4 * ARENA_PAGE);
    CHECK(runs[1].vaddr == 0x08000000u + 5 * ARENA_PAGE && runs[1].size == 5 * ARENA_PAGE);
    CHECK(arena.committed_pages == 10 && arena_count_runs(&arena) == 1);
    CHECK(arena.map_calls == 3);
    /* Committing what is committed does nothing. */
    CHECK(arena_commit(&arena, 0x08000000u, 10 * ARENA_PAGE, runs, 16, &count) == 0 && count == 0);
    CHECK(arena.map_calls == 3);
    /* Bad ranges. */
    CHECK(arena_commit(&arena, 0x08000000u + 100, ARENA_PAGE, NULL, 0, NULL) == ARENA_BAD_ARGS);
    CHECK(arena_commit(&arena, 0x40000000u, ARENA_PAGE, NULL, 0, NULL) == ARENA_BAD_ARGS);
    CHECK(arena_commit(&arena, 0x3FFFF000u, 2 * ARENA_PAGE, NULL, 0, NULL) == ARENA_BAD_ARGS); /* crosses the end */
    CHECK(arena.map_calls == 3 && arena.committed_pages == 10);
    CHECK(arena_decommit(&arena, 0x08000000u, 10 * ARENA_PAGE) == 0);
    CHECK(arena.committed_pages == 0 && arena.unmap_calls == 1 && arena_count_runs(&arena) == 0);

    /* 20 000 planned operations against an independent per-page model. */
    ArenaRng rng;
    arena_rng_seed(&rng, 0x4D4834ull);
    uint64_t commits = 0, decommits = 0, max_runs = 0, noops = 0;
    for (int n = 0; n < 20000; n++) {
        ArenaOp op;
        arena_plan_op(&rng, &arena.layout, arena.committed_pages, &op);
        uint64_t off;
        CHECK(arena_offset(&arena.layout, op.vaddr, op.size, &off) == 0);
        CHECK(op.size >= ARENA_PAGE && op.size <= 8 * MIB && (uint64_t)op.vaddr + op.size <= ARENA_MANAGED_END);
        const uint64_t first = off / ARENA_PAGE, pages = op.size / ARENA_PAGE;

        if (op.commit) {
            commits++;
            ArenaRun new_runs[1024];
            size_t new_count = 0;
            CHECK(arena_commit(&arena, op.vaddr, op.size, new_runs, 1024, &new_count) == 0);
            uint64_t new_pages = 0;
            for (size_t r = 0; r < new_count; r++) {
                new_pages += new_runs[r].size / ARENA_PAGE;
                if (r > 0)
                    CHECK(new_runs[r - 1].vaddr + new_runs[r - 1].size < new_runs[r].vaddr); /* maximal runs */
                /* newly committed pages read zero, and the probe writes into them */
                uint64_t o;
                CHECK(arena_offset(&arena.layout, new_runs[r].vaddr, new_runs[r].size, &o) == 0);
                for (uint64_t i = 0; i < new_runs[r].size; i += 509)
                    CHECK(backing[o + i] == 0);
                backing[o] = 0xA5;
                backing[o + new_runs[r].size - 1] = 0x5A;
            }
            uint64_t expected_new = 0;
            for (uint64_t p = 0; p < pages; p++)
                expected_new += !model[first + p];
            CHECK(new_pages == expected_new);
            noops += expected_new == 0;
            memset(model + first, 1, (size_t)pages);
        } else {
            decommits++;
            CHECK(arena_decommit(&arena, op.vaddr, op.size) == 0);
            for (uint64_t i = 0; i < op.size; i += 509)
                CHECK(backing[off + i] == 0);
            memset(model + first, 0, (size_t)pages);
        }
        if (n % 64 == 0) {
            uint64_t total = 0;
            for (uint64_t p = 0; p < backing_bytes / ARENA_PAGE; p++)
                total += model[p];
            CHECK(total == arena.committed_pages);
            CHECK(memcmp(model, state, (size_t)(backing_bytes / ARENA_PAGE)) == 0);
            const uint64_t live = arena_count_runs(&arena);
            if (live > max_runs)
                max_runs = live;
        }
    }
    CHECK(fake.violations == 0 && arena.failures == 0);
    CHECK(arena.map_calls > 0 && arena.unmap_calls > 0);

    /* Release: decommit everything, the fake must hold nothing. */
    for (unsigned i = 0; i < arena.layout.count; i++)
        CHECK(arena_decommit(&arena, arena.layout.regions[i].vaddr, arena.layout.regions[i].size) == 0);
    uint64_t still = 0;
    for (uint32_t p = 0; p < WINDOW_PAGES; p++)
        still += fake.mapped[p];
    CHECK(still == 0 && arena.committed_pages == 0);
    for (uint64_t i = 0; i < backing_bytes; i += 4093)
        CHECK(backing[i] == 0);

    /* A failing map: pages committed before the failure stay committed and are accounted for. */
    fake.calls = 0;
    fake.fail_after = 1;
    CHECK(arena_commit(&arena, 0x08000000u + 2 * ARENA_PAGE, ARENA_PAGE, NULL, 0, NULL) == 0); /* call 0 ok */
    CHECK(arena_commit(&arena, 0x08000000u, 6 * ARENA_PAGE, NULL, 0, NULL) == 0xFA01u);        /* first run fails */
    CHECK(arena.failures == 1 && arena.first_failure == 0xFA01u && arena.committed_pages == 1);
    fake.fail_after = UINT64_MAX;
    CHECK(arena_commit(&arena, 0x08000000u, 6 * ARENA_PAGE, NULL, 0, NULL) == 0 && arena.committed_pages == 6);

    printf("{\"ops\":{\"commit\":%" PRIu64 ",\"decommit\":%" PRIu64 ",\"commit_noop\":%" PRIu64
           ",\"map_calls\":%" PRIu64 ",\"unmap_calls\":%" PRIu64 ",\"peak_pages\":%" PRIu64
           ",\"max_live_runs\":%" PRIu64 "}}\n",
           commits, decommits, noops, arena.map_calls, arena.unmap_calls, arena.peak_committed_pages, max_runs);

    free(backing);
    free(state);
    free(model);
    free(fake.mapped);
    free(fake.backing_of);
}

int main(void)
{
    test_layout();
    test_rng_and_stats();
    test_runs();
    test_commit_decommit();
    printf("{\"probe\":\"arena-logic-v1\",\"checks\":%d,\"failures\":%d}\n", g_checks, g_failures);
    return g_failures == 0 ? 0 : 1;
}
