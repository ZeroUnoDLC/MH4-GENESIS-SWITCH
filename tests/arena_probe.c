/*
 * S6-06: memory_probe v3. native's memory contract (native/src/memory/host.h at 4115c4ec:
 * Reserve 4 GiB + 64 KiB, Commit zero-filled RW, Decommit so that a later Commit reads zero)
 * on the technique that Dekopon already runs on Horizon (src/core/arm/dynarmic/horizon_arena.cpp):
 *
 *   backing  aligned_alloc -> svcMapProcessCodeMemory -> svcSetProcessMemoryPermission(Rw)
 *            (heap memory becomes AliasCodeData, the only state that may be aliased)
 *   window   virtmemFindAslr(4 GiB + 64 KiB) + virtmemAddReservation: address space only
 *   Commit   svcMapProcessMemory(window + vaddr <- backing + fixed_offset(vaddr))
 *   Decommit svcUnmapProcessMemory + memset of the backing range
 *
 * The call that fails on Horizon, svcMapPhysicalMemory (E15, 0xfa01), is not used. The logic of
 * Commit/Decommit (offset map, run coalescing, zeroing) is tests/arena_logic.c, which also runs on
 * the PC; this file adds the kernel calls, the timing and the stress tests. Switch only, no game code.
 */
#include "arena_probe.h"

#include "arena_logic.h"

#include <inttypes.h>
#include <malloc.h>
#include <setjmp.h>
#include <stdalign.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <switch.h>

#ifndef MH4G_ARENA_BACKING_MIB
#define MH4G_ARENA_BACKING_MIB 384
#endif
#define DEFAULT_OPS 20000u
#define DEFAULT_SEED UINT64_C(0x4D48344745)   /* "MH4GE" */
/* Test 2 stops here unless blocks=<n> says otherwise. The memory blocks come from a kernel slab the
 * whole system shares (SystemResourceSize is 0 for this process), so the default stays at ten times
 * what native's guest needs (hundreds of live ranges) instead of hunting the limit on the director's
 * console; blocks=<n> goes further on purpose. */
#define DEFAULT_BLOCKS 4000u
#define BLOCKS_PASS 2000u                     /* test 2 passes with this many isolated ranges */
#define MAX_NEW_RUNS 1024u                    /* 8 MiB of alternating pages */

#define KIB UINT64_C(1024)
#define MIB (1024 * KIB)
#define GIB (1024 * MIB)

/* ---- output ---- */

static int g_checks, g_failures;

static void say(const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    vprintf(fmt, args);
    va_end(args);
    fflush(stdout);
}

static void verdict(bool ok, const char *fmt, ...)
{
    g_checks++;
    if (!ok)
        g_failures++;
    printf(ok ? "PASS " : "FAIL ");
    va_list args;
    va_start(args, fmt);
    vprintf(fmt, args);
    va_end(args);
    printf("\n");
    fflush(stdout);
}

static u64 now_ns(void)
{
    return armTicksToNs(armGetSystemTick());
}

static u64 process_info(u32 id)
{
    u64 value = 0;
    return R_SUCCEEDED(svcGetInfo(&value, id, CUR_PROCESS_HANDLE, 0)) ? value : 0;
}

/* ---- arguments ---- */

static int g_argc;
static char **g_argv;

void arena_probe_set_args(int argc, char **argv)
{
    g_argc = argc;
    g_argv = argv;
}

typedef struct {
    bool guard;
    u64 backing_mib;
    u32 ops;
    u64 seed;
    u32 blocks;
} Options;

static Options parse_args(void)
{
    Options opt = {false, MH4G_ARENA_BACKING_MIB, DEFAULT_OPS, DEFAULT_SEED, DEFAULT_BLOCKS};
    for (int i = 1; i < g_argc; i++) {
        const char *arg = g_argv[i];
        if (strcmp(arg, "guard") == 0)
            opt.guard = true;
        else if (strncmp(arg, "backing=", 8) == 0)
            opt.backing_mib = strtoull(arg + 8, NULL, 0);
        else if (strncmp(arg, "ops=", 4) == 0)
            opt.ops = (u32)strtoul(arg + 4, NULL, 0);
        else if (strncmp(arg, "seed=", 5) == 0)
            opt.seed = strtoull(arg + 5, NULL, 0);
        else if (strncmp(arg, "blocks=", 7) == 0)
            opt.blocks = (u32)strtoul(arg + 7, NULL, 0);
    }
    return opt;
}

/* ---- the arena on Horizon ---- */

typedef struct {
    Handle self;
    u64 backing_size;
    void *heap;      /* the aligned_alloc block: inaccessible while it is aliased */
    u8 *canonical;   /* AliasCodeData view of the backing: what every window page duplicates */
    VirtmemReservation *canonical_reservation;
    u8 *window;
    VirtmemReservation *window_reservation;
    bool code_mapped;
    u8 *state;
    Arena arena;
} Ctx;

static u32 svc_map(void *ctx, u64 window_off, u64 backing_off, u64 size)
{
    Ctx *x = ctx;
    return svcMapProcessMemory(x->window + window_off, x->self, (u64)(uintptr_t)(x->canonical + backing_off), size);
}

static u32 svc_unmap(void *ctx, u64 window_off, u64 backing_off, u64 size)
{
    Ctx *x = ctx;
    return svcUnmapProcessMemory(x->window + window_off, x->self, (u64)(uintptr_t)(x->canonical + backing_off), size);
}

static void print_us(const char *label, const ArenaStats *st)
{
#define US(v) (unsigned)((v) / 1000), (unsigned)((v) % 1000 / 100)
    say("INFO %s n=%zu us min=%u.%u median=%u.%u p99=%u.%u max=%u.%u total_ms=%u\n", label, st->n, US(st->min),
        US(st->median), US(st->p99), US(st->max), (unsigned)(st->sum / 1000000));
#undef US
}

/* Reserve + backing, step by step with the result code and the time of each. */
static bool setup(Ctx *x, u64 backing_mib)
{
    memset(x, 0, sizeof *x);
    x->self = envGetOwnProcessHandle();
    x->backing_size = backing_mib * MIB;

    static const struct {
        unsigned number;
        const char *name;
    } needed[] = {
        {0x73, "svcSetProcessMemoryPermission"}, {0x74, "svcMapProcessMemory"},
        {0x75, "svcUnmapProcessMemory"},         {0x77, "svcMapProcessCodeMemory"},
        {0x78, "svcUnmapProcessCodeMemory"},
    };
    bool hinted = x->self != INVALID_HANDLE;
    for (size_t i = 0; i < sizeof needed / sizeof needed[0]; i++) {
        if (!envIsSyscallHinted(needed[i].number)) {
            say("INFO syscall not hinted: %s\n", needed[i].name);
            hinted = false;
        }
    }
    verdict(hinted, "setup.syscalls own_handle=%s", x->self != INVALID_HANDLE ? "yes" : "no");
    if (!hinted)
        return false;

    u64 t = now_ns();
    x->heap = aligned_alloc(ARENA_PAGE, x->backing_size);
    verdict(x->heap != NULL, "setup.backing_alloc mib=%" PRIu64 " ms=%u", backing_mib, (unsigned)((now_ns() - t) / 1000000));
    if (!x->heap)
        return false;
    /* aligned_alloc does not zero, and hbloader keeps one heap across NROs: the first console run
     * (2026-11-29) read what earlier programs left in the backing on fresh Commits. native's contract
     * is that a fresh Commit reads zero, so the backing is zeroed once, while it is still accessible. */
    t = now_ns();
    memset(x->heap, 0, x->backing_size);
    say("INFO setup.backing_zero mib=%" PRIu64 " ms=%u\n", backing_mib, (unsigned)((now_ns() - t) / 1000000));

    virtmemLock();
    x->canonical = virtmemFindCodeMemory(x->backing_size, ARENA_PAGE);
    x->canonical_reservation = x->canonical ? virtmemAddReservation(x->canonical, x->backing_size) : NULL;
    virtmemUnlock();
    verdict(x->canonical_reservation != NULL, "setup.code_address_space addr=%p", (void *)x->canonical);
    if (!x->canonical_reservation)
        return false;

    t = now_ns();
    Result rc = svcMapProcessCodeMemory(x->self, (u64)(uintptr_t)x->canonical, (u64)(uintptr_t)x->heap, x->backing_size);
    verdict(R_SUCCEEDED(rc), "setup.MapProcessCodeMemory rc=0x%x ms=%u", rc, (unsigned)((now_ns() - t) / 1000000));
    if (R_FAILED(rc))
        return false;
    x->code_mapped = true;

    t = now_ns();
    rc = svcSetProcessMemoryPermission(x->self, (u64)(uintptr_t)x->canonical, x->backing_size, Perm_Rw);
    verdict(R_SUCCEEDED(rc), "setup.SetProcessMemoryPermission(Rw) rc=0x%x ms=%u", rc, (unsigned)((now_ns() - t) / 1000000));
    if (R_FAILED(rc))
        return false;

    t = now_ns();
    virtmemLock();
    x->window = virtmemFindAslr(ARENA_WINDOW_BYTES, 0);
    x->window_reservation = x->window ? virtmemAddReservation(x->window, ARENA_WINDOW_BYTES) : NULL;
    virtmemUnlock();
    verdict(x->window_reservation != NULL, "setup.Reserve(4GiB+64KiB) addr=%p us=%u", (void *)x->window,
            (unsigned)((now_ns() - t) / 1000));
    if (!x->window_reservation)
        return false;

    x->state = calloc(1, x->backing_size / ARENA_PAGE);
    const ArenaBackend backend = {svc_map, svc_unmap, x};
    const bool ok = x->state && arena_init(&x->arena, x->backing_size, backend, x->canonical, x->state) == 0;
    verdict(ok, "setup.layout used_mib=%u regions=%u", ok ? (unsigned)(x->arena.layout.used_bytes / MIB) : 0,
            ok ? x->arena.layout.count : 0);
    if (ok) {
        for (unsigned i = 0; i < x->arena.layout.count; i++) {
            const ArenaRegion *r = &x->arena.layout.regions[i];
            say("INFO region %-6s vaddr=0x%08x size_kib=%u backing_off_kib=%u\n", r->name, r->vaddr,
                r->size / 1024, (unsigned)(r->backing_off / 1024));
        }
    }
    return ok;
}

/* Test 5. */
static void teardown(Ctx *x, u64 used_at_start)
{
    bool clean = true;
    if (x->state && x->arena.layout.count) {
        for (unsigned i = 0; i < x->arena.layout.count; i++) {
            const ArenaRegion *r = &x->arena.layout.regions[i];
            clean &= arena_decommit(&x->arena, r->vaddr, r->size) == 0;
        }
        clean &= x->arena.committed_pages == 0;
    }
    verdict(clean, "release.decommit_all committed_pages=%" PRIu64 " failures=%" PRIu64, x->arena.committed_pages,
            x->arena.failures);

    Result rc = 0;
    if (x->code_mapped) {
        rc = svcUnmapProcessCodeMemory(x->self, (u64)(uintptr_t)x->canonical, (u64)(uintptr_t)x->heap, x->backing_size);
        verdict(R_SUCCEEDED(rc), "release.UnmapProcessCodeMemory rc=0x%x", rc);
    }
    virtmemLock();
    if (x->window_reservation)
        virtmemRemoveReservation(x->window_reservation);
    if (x->canonical_reservation)
        virtmemRemoveReservation(x->canonical_reservation);
    virtmemUnlock();
    /* Freed only when the kernel gave the heap pages back: freeing aliased pages would be worse than a leak. */
    if (x->heap && (!x->code_mapped || R_SUCCEEDED(rc)))
        free(x->heap);
    free(x->state);
    const u64 used_now = process_info(InfoType_UsedMemorySize);
    verdict(used_now <= used_at_start + 4 * MIB, "release.memory used_mib_start=%u used_mib_end=%u",
            (unsigned)(used_at_start / MIB), (unsigned)(used_now / MIB));
}

/* ---- test 1: random Commit/Decommit ---- */

static bool query_unmapped(const u8 *address, MemoryInfo *info)
{
    u32 page_info;
    return R_SUCCEEDED(svcQueryMemory(info, &page_info, (u64)(uintptr_t)address)) && info->type == MemType_Unmapped;
}

static u32 stamp_of(u64 page, u32 epoch)
{
    return ((u32)(page * 0x9E3779B1u) ^ (epoch * 0x85EBCA6Bu)) | 1u;
}

/* The page's first and last word, through the window. */
static volatile u32 *first_word(const Ctx *x, u32 vaddr)
{
    return (volatile u32 *)(x->window + vaddr);
}

static volatile u32 *last_word(const Ctx *x, u32 vaddr)
{
    return (volatile u32 *)(x->window + vaddr + ARENA_PAGE - 4);
}

static void test_recommit_zero(Ctx *x)
{
    /* Full-content check, once: dirty 8 MiB, Decommit, Commit, every byte must read zero. */
    const ArenaRegion *heap = &x->arena.layout.regions[1]; /* "heap" */
    const u32 vaddr = heap->vaddr, size = heap->size < 8 * MIB ? heap->size : (u32)(8 * MIB);
    bool ok = arena_commit(&x->arena, vaddr, size, NULL, 0, NULL) == 0;
    if (ok) {
        memset(x->window + vaddr, 0xC3, size);
        ok = arena_decommit(&x->arena, vaddr, size) == 0 && arena_commit(&x->arena, vaddr, size, NULL, 0, NULL) == 0;
    }
    u64 nonzero = 0;
    if (ok) {
        const u64 *words = (const u64 *)(x->window + vaddr);
        for (u64 i = 0; i < size / 8; i++)
            nonzero += words[i] != 0;
        ok = nonzero == 0;
    }
    verdict(ok, "T1a recommit_zero %uMiB dirty(0xC3) -> Decommit -> Commit nonzero_words=%" PRIu64,
            (unsigned)(size / MIB), nonzero);
    arena_decommit(&x->arena, vaddr, size);
}

static void test_random(Ctx *x, const Options *opt)
{
    test_recommit_zero(x);

    const u64 page_count = x->backing_size / ARENA_PAGE;
    u32 *commit_ns = malloc(opt->ops * sizeof(u32));
    u32 *decommit_ns = malloc(opt->ops * sizeof(u32));
    u32 *stamps = calloc(page_count, sizeof(u32));
    if (!commit_ns || !decommit_ns || !stamps) {
        verdict(false, "T1 out of memory for the statistics");
        free(commit_ns);
        free(decommit_ns);
        free(stamps);
        return;
    }
    size_t commit_n = 0, decommit_n = 0;
    u64 commits = 0, decommits = 0, noops = 0, calls_failed = 0, zero_bad = 0, stamp_bad = 0, backing_bad = 0;
    u64 max_runs = 0, full_scans = 0;
    u32 first_rc = 0;

    ArenaRng rng, sample;
    arena_rng_seed(&rng, opt->seed);
    arena_rng_seed(&sample, opt->seed ^ UINT64_C(0xA5A5A5A5));
    say("INFO T1 ops=%u seed=0x%" PRIx64 " sizes=4KiB..8MiB log-uniform\n", opt->ops, opt->seed);

    const u64 t_start = now_ns();
    for (u32 n = 0; n < opt->ops; n++) {
        ArenaOp op;
        arena_plan_op(&rng, &x->arena.layout, x->arena.committed_pages, &op);
        u64 off;
        arena_offset(&x->arena.layout, op.vaddr, op.size, &off);
        const u64 first_page = off / ARENA_PAGE, pages = op.size / ARENA_PAGE;

        if (op.commit) {
            commits++;
            ArenaRun runs[MAX_NEW_RUNS];
            size_t run_count = 0;
            const u64 t0 = now_ns();
            const u32 rc = arena_commit(&x->arena, op.vaddr, op.size, runs, MAX_NEW_RUNS, &run_count);
            const u64 dt = now_ns() - t0;
            if (rc != 0) {
                if (calls_failed++ == 0)
                    first_rc = rc;
                continue;
            }
            if (run_count == 0) {
                noops++;
            } else {
                commit_ns[commit_n++] = (u32)dt;
                if (run_count > MAX_NEW_RUNS)
                    run_count = MAX_NEW_RUNS;
                for (size_t r = 0; r < run_count; r++) {
                    u64 run_off;
                    arena_offset(&x->arena.layout, runs[r].vaddr, runs[r].size, &run_off);
                    const u64 run_page = run_off / ARENA_PAGE;
                    const bool scan = commits % 64 == 0; /* every 64th Commit: every word of the new run */
                    if (scan) {
                        const u64 *words = (const u64 *)(x->window + runs[r].vaddr);
                        for (u64 i = 0; i < runs[r].size / 8; i++)
                            zero_bad += words[i] != 0;
                        full_scans++;
                    }
                    for (u32 p = 0; p < runs[r].size / ARENA_PAGE; p++) {
                        const u32 page_vaddr = runs[r].vaddr + p * ARENA_PAGE;
                        volatile u32 *head = first_word(x, page_vaddr), *tail = last_word(x, page_vaddr);
                        zero_bad += *head != 0;
                        zero_bad += *tail != 0;
                        const u32 stamp = stamp_of(run_page + p, n);
                        *head = stamp;
                        *tail = ~stamp;
                        stamps[run_page + p] = stamp;
                    }
                }
            }
            /* Pages that were already committed must have kept their stamp (the new maps must not clobber). */
            for (int s = 0; s < 4; s++) {
                const u64 p = first_page + arena_rng_below(&sample, pages);
                if (stamps[p] != 0 && x->state[p]) {
                    const int64_t va = arena_vaddr_of_backing_page(&x->arena.layout, p);
                    stamp_bad += *first_word(x, (u32)va) != stamps[p] || *last_word(x, (u32)va) != ~stamps[p];
                }
            }
        } else {
            decommits++;
            const u64 t0 = now_ns();
            const u32 rc = arena_decommit(&x->arena, op.vaddr, op.size);
            const u64 dt = now_ns() - t0;
            if (rc != 0) {
                if (calls_failed++ == 0)
                    first_rc = rc;
                continue;
            }
            decommit_ns[decommit_n++] = (u32)dt;
            memset(stamps + first_page, 0, (size_t)pages * sizeof(u32));
            /* The backing, seen through its own mapping, must be zero now (that is what the next Commit shows). */
            for (int s = 0; s < 8; s++) {
                const u64 p = first_page + arena_rng_below(&sample, pages);
                const u32 *view = (const u32 *)(x->canonical + p * ARENA_PAGE);
                backing_bad += view[0] != 0 || view[ARENA_PAGE / 4 - 1] != 0;
            }
        }
        if (n % 100 == 0) {
            const u64 runs_now = arena_count_runs(&x->arena);
            if (runs_now > max_runs)
                max_runs = runs_now;
        }
        if ((n + 1) % 5000 == 0)
            say("INFO T1 progress ops=%u committed_mib=%u live_runs=%u elapsed_ms=%u\n", n + 1,
                (unsigned)(x->arena.committed_pages * ARENA_PAGE / MIB), (unsigned)arena_count_runs(&x->arena),
                (unsigned)((now_ns() - t_start) / 1000000));
    }
    const u64 total_ms = (now_ns() - t_start) / 1000000;

    ArenaStats cs, ds;
    arena_stats(commit_ns, commit_n, &cs);
    arena_stats(decommit_ns, decommit_n, &ds);
    print_us("T1 commit  ", &cs);
    print_us("T1 decommit", &ds);
    say("INFO T1 commits=%" PRIu64 " (no-op %" PRIu64 ") decommits=%" PRIu64 " map_calls=%" PRIu64
        " unmap_calls=%" PRIu64 " peak_committed_mib=%u max_live_runs=%u full_scans=%" PRIu64 " total_ms=%u\n",
        commits, noops, decommits, x->arena.map_calls, x->arena.unmap_calls,
        (unsigned)(x->arena.peak_committed_pages * ARENA_PAGE / MIB), (unsigned)max_runs, full_scans, (unsigned)total_ms);
    verdict(calls_failed == 0 && zero_bad == 0 && stamp_bad == 0 && backing_bad == 0,
            "T1 random_commit_decommit ops=%u failed_calls=%" PRIu64 " first_rc=0x%x nonzero_after_commit=%" PRIu64
            " stamp_lost=%" PRIu64 " backing_not_zeroed=%" PRIu64,
            opt->ops, calls_failed, first_rc, zero_bad, stamp_bad, backing_bad);

    /* Everything back to nothing before the next test. */
    bool clean = true;
    for (unsigned i = 0; i < x->arena.layout.count; i++)
        clean &= arena_decommit(&x->arena, x->arena.layout.regions[i].vaddr, x->arena.layout.regions[i].size) == 0;
    MemoryInfo info;
    verdict(clean && x->arena.committed_pages == 0 && query_unmapped(x->window, &info),
            "T1 decommit_all committed_pages=%" PRIu64, x->arena.committed_pages);
    free(commit_ns);
    free(decommit_ns);
    free(stamps);
}

/* ---- test 2: how many isolated ranges the kernel accepts ---- */

static void test_blocks(Ctx *x, const Options *opt)
{
    /* Range i: one page of the backing at page 2i, shown at window page 2i. Both the source and the
     * destination have a gap after every range, so neither side can merge neighbours. */
    u64 limit = x->backing_size / ARENA_PAGE / 2;
    if (limit > opt->blocks)
        limit = opt->blocks;
    const u64 checkpoints[] = {1000, 5000, 10000, 20000, 40000};
    size_t next = 0;
    u64 mapped = 0;
    u32 first_rc = 0;
    const u64 used_before = process_info(InfoType_UsedMemorySize);
    const u64 t_start = now_ns();
    u64 t_last = t_start;
    say("INFO T2 trying up to %" PRIu64 " isolated 1-page ranges (blocks=<n> raises the cap)\n", limit);
    for (u64 i = 0; i < limit; i++) {
        const u32 rc = svc_map(x, i * 2 * ARENA_PAGE, i * 2 * ARENA_PAGE, ARENA_PAGE);
        if (rc != 0) {
            first_rc = rc;
            break;
        }
        mapped++;
        const bool at_checkpoint = next < sizeof checkpoints / sizeof checkpoints[0] && mapped == checkpoints[next];
        if (at_checkpoint || mapped == limit) {
            const u64 t = now_ns();
            say("INFO T2 ranges=%" PRIu64 " ok total_ms=%u avg_us=%u last_batch_ms=%u used_kib=%" PRIu64 "\n", mapped,
                (unsigned)((t - t_start) / 1000000), (unsigned)((t - t_start) / 1000 / mapped),
                (unsigned)((t - t_last) / 1000000), process_info(InfoType_UsedMemorySize) / KIB);
            t_last = t;
            next += at_checkpoint;
        }
    }
    if (first_rc != 0)
        say("INFO T2 first failure at range %" PRIu64 " rc=0x%x (pages mapped before it: %" PRIu64 ", used delta kib=%" PRId64
            ")\n", mapped, first_rc, mapped,
            (s64)(process_info(InfoType_UsedMemorySize) - used_before) / (s64)KIB);

    /* Undo them all and prove the kernel gave everything back. */
    const u64 t_unmap = now_ns();
    u64 unmap_failed = 0;
    u32 unmap_rc = 0;
    for (u64 i = 0; i < mapped; i++) {
        const u32 rc = svc_unmap(x, i * 2 * ARENA_PAGE, i * 2 * ARENA_PAGE, ARENA_PAGE);
        if (rc != 0 && unmap_failed++ == 0)
            unmap_rc = rc;
    }
    MemoryInfo info;
    const bool gone = query_unmapped(x->window, &info);
    say("INFO T2 unmapped %" PRIu64 " ranges in %u ms\n", mapped, (unsigned)((now_ns() - t_unmap) / 1000000));
    verdict(unmap_failed == 0 && gone, "T2 unmap_all failed=%" PRIu64 " rc=0x%x window_start_unmapped=%s", unmap_failed,
            unmap_rc, gone ? "yes" : "no");

    /* Pass: BLOCKS_PASS isolated ranges accepted (native's guest needs hundreds). The limit, if any, is the result. */
    verdict(mapped >= BLOCKS_PASS || (first_rc == 0 && mapped == limit),
            "T2 block_limit isolated_ranges_mapped=%" PRIu64 " limit_hit=%s first_rc=0x%x", mapped,
            first_rc != 0 ? "yes" : "no (cap reached)", first_rc);
}

/* ---- tests 3 and 4: the top of the managed range and the guard ---- */

static jmp_buf g_fault_jmp;
static volatile int g_fault_armed;
static volatile u64 g_fault_far, g_fault_pc, g_fault_esr;

/* libnx hands the handler a thread-exception dump and, when it returns, ends the process. Test 4
 * leaves through longjmp instead, which only works because libnx's stub has already returned from
 * the kernel's exception state (svcReturnFromException) before it calls the handler. */
alignas(16) u8 __nx_exception_stack[0x4000];
u64 __nx_exception_stack_size = sizeof __nx_exception_stack;

void __libnx_exception_handler(ThreadExceptionDump *ctx);
void __libnx_exception_handler(ThreadExceptionDump *ctx)
{
    if (!g_fault_armed)
        return;
    g_fault_far = ctx->far.x;
    g_fault_pc = ctx->pc.x;
    g_fault_esr = ctx->esr;
    g_fault_armed = 0;
    longjmp(g_fault_jmp, 1);
}

static void test_top_and_guard(Ctx *x)
{
    const u32 top_page = 0x3FFF0000u;
    const bool committed = arena_commit(&x->arena, top_page, 64 * KIB, NULL, 0, NULL) == 0;
    verdict(committed, "T3 commit top 64KiB at guest 0x%08x rc=0x%x", top_page, (unsigned)x->arena.first_failure);
    if (committed) {
        volatile u32 *word = (volatile u32 *)(x->window + 0x3FFFFFFCu);
        const u32 before = *word;
        *word = 0xC0FFEE11u;
        const bool readback = *word == 0xC0FFEE11u;
        u64 off;
        arena_offset(&x->arena.layout, top_page, 64 * KIB, &off);
        /* The same bytes through the backing's own mapping: the window really is an alias. */
        const bool alias = *(volatile u32 *)(x->canonical + off + 0xFFFC) == 0xC0FFEE11u;
        verdict(before == 0 && readback && alias, "T3 read/write window+0x3FFFFFFC initial=0x%x readback=%s via_backing=%s",
                before, readback ? "ok" : "BAD", alias ? "ok" : "BAD");
    }

    /* The 64 KiB after the 4 GiB must be unmapped. Only asked about, never touched. */
    MemoryInfo info = {0};
    u32 page_info;
    const u64 guard = (u64)(uintptr_t)x->window + 4 * GIB;
    const Result rc = svcQueryMemory(&info, &page_info, guard);
    const bool covers = info.addr <= guard && info.addr + info.size >= guard + 64 * KIB;
    verdict(R_SUCCEEDED(rc) && info.type == MemType_Unmapped && covers,
            "T3 guard window+4GiB..+64KiB unmapped type=%u block=0x%" PRIx64 "+0x%" PRIx64, (unsigned)info.type, (u64)info.addr,
            (u64)info.size);
    const Result rc_gap = svcQueryMemory(&info, &page_info, (u64)(uintptr_t)x->window + 0x40000000u);
    verdict(R_SUCCEEDED(rc_gap) && info.type == MemType_Unmapped, "T3 beyond managed range window+0x40000000 unmapped type=%u",
            (unsigned)info.type);
    arena_decommit(&x->arena, top_page, 64 * KIB);
}

static void test_guard_fault(Ctx *x)
{
    volatile u32 *target = (volatile u32 *)(x->window + 4 * GIB);
    say("INFO T4 writing to window+4GiB (%p), expecting a data abort that the handler catches\n", (void *)target);
    g_fault_far = g_fault_pc = g_fault_esr = 0;
    if (setjmp(g_fault_jmp) == 0) {
        g_fault_armed = 1;
        *target = 0x1BADB002u;
        g_fault_armed = 0;
        verdict(false, "T4 guard write did not fault (the guard is mapped!)");
        return;
    }
    const bool exact = g_fault_far == (u64)(uintptr_t)target;
    verdict(exact, "T4 guard fault caught far=window+0x%" PRIx64 " expected=window+0x100000000 pc_in_module=%s esr_ec=0x%x",
            (u64)(g_fault_far - (u64)(uintptr_t)x->window), g_fault_pc != 0 ? "yes" : "no", (unsigned)((g_fault_esr >> 26) & 0x3F));
}

/* ---- the probe ---- */

int run_arena_probe(void)
{
    const Options opt = parse_args();
    const AppletType applet = appletGetAppletType();
    say("{\"probe\":\"memory-v3-arena\",\"applet_type\":%d,\"backing_mib\":%" PRIu64 ",\"ops\":%u,\"guard_test\":%s}\n",
        (int)applet, opt.backing_mib, opt.ops, opt.guard ? "true" : "false");
    const u64 total = process_info(InfoType_TotalMemorySize), used = process_info(InfoType_UsedMemorySize);
    const struct mallinfo heap = mallinfo();
    say("{\"budget\":{\"total_mib\":%" PRIu64 ",\"used_mib\":%" PRIu64 ",\"outside_heap_mib\":%" PRIu64
        ",\"heap_arena_mib\":%u,\"heap_override_mib\":%" PRIu64 "}}\n",
        total / MIB, used / MIB, (total - used) / MIB, (unsigned)(heap.arena / MIB), envGetHeapOverrideSize() / MIB);
    say("{\"regions\":{\"aslr\":\"0x%" PRIx64 "+%" PRIu64 "MiB\",\"alias\":\"0x%" PRIx64 "+%" PRIu64 "MiB\"}}\n",
        process_info(InfoType_AslrRegionAddress), process_info(InfoType_AslrRegionSize) / MIB,
        process_info(InfoType_AliasRegionAddress), process_info(InfoType_AliasRegionSize) / MIB);
    verdict(applet == AppletType_Application || applet == AppletType_SystemApplication,
            "mode applet_type=%d (application mode needs hbmenu opened with R on a game)", (int)applet);

    static Ctx ctx;
    if (setup(&ctx, opt.backing_mib)) {
        test_random(&ctx, &opt);
        test_blocks(&ctx, &opt);
        test_top_and_guard(&ctx);
        if (opt.guard)
            test_guard_fault(&ctx);
        else
            say("INFO T4 skipped (run with the argument `guard` to enable it)\n");
    }
    teardown(&ctx, used);

    say("{\"probe\":\"memory-v3-arena\",\"checks\":%d,\"failures\":%d}\n", g_checks, g_failures);
    say("arena_probe: done\n");
    return g_failures == 0 ? 0 : 1;
}
