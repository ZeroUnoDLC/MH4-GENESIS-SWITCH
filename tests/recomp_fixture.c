/*
 * G05 fixture: the code emitted by tools/recomp_probe.py, linked statically and dispatched through
 * upstream's rc_code_init/rc_call contract (RHost v6). Built with RC_CALL_COUNTS so the output shows
 * which translated functions actually ran, and with a deliberately absent target that must reach
 * the host fallback.
 */
#include "recomp_fixture.h"

#include <stdbool.h>
#include <stdio.h>

#include "recomp.h"

int rc_code_init(const RHost *host, RCodeInfo *info);
u32 rc_call_counts(u32 *out, u32 max);

/* tools/recomp_probe.py: ARM `add r0, r0, #7; bx lr`, then Thumb `adds r0, #3; bx lr`. */
#define ARM_ENTRY UINT32_C(0x100000)
#define THUMB_ENTRY UINT32_C(0x100008)
#define THUMB_BIT UINT32_C(1)
#define MISSING_TARGET UINT32_C(0x100100)
#define RETURN_ADDRESS UINT32_C(0x2000)
#define MAX_COUNTED 8

static unsigned fallbacks;
static unsigned unexpected;
static u32 last_fallback;

/* Production hosts interpret targets missing from the table; here each one is only counted. */
static void host_call(RCtx *ctx, u32 target)
{
    (void)ctx;
    fallbacks++;
    last_fallback = target;
}

/* Two leaf functions never trap, make system calls, run out of budget or touch guest memory. */
static void host_svc(RCtx *ctx, u32 imm, u32 next_pc)
{
    (void)ctx;
    (void)imm;
    (void)next_pc;
    unexpected++;
}

static void host_trap(RCtx *ctx, u32 pc, u32 kind)
{
    (void)ctx;
    (void)pc;
    (void)kind;
    unexpected++;
}

static void host_bad_return(RCtx *ctx, u32 got, u32 expected)
{
    (void)ctx;
    (void)got;
    (void)expected;
    unexpected++;
}

static void host_budget(RCtx *ctx)
{
    ctx->budget = 100;
    unexpected++;
}

static u32 host_slow_read(RCtx *ctx, u32 address, u32 size)
{
    (void)ctx;
    (void)address;
    (void)size;
    unexpected++;
    return 0;
}

static void host_slow_write(RCtx *ctx, u32 address, u32 value, u32 size)
{
    (void)ctx;
    (void)address;
    (void)value;
    (void)size;
    unexpected++;
}

static const RHost host = {
    .version = RC_HOST_VERSION,
    .ctx_size = sizeof(RCtx),
    .call = host_call,
    .svc = host_svc,
    .trap = host_trap,
    .bad_return = host_bad_return,
    .budget = host_budget,
    .slow_read = host_slow_read,
    .slow_write = host_slow_write,
};

typedef struct {
    unsigned checks;
    unsigned failures;
} Results;

static void check(Results *results, const char *name, bool passed)
{
    results->checks++;
    if (!passed) {
        printf("FAIL %s\n", name);
        results->failures++;
    }
}

/* Times RC_CALL_COUNTS saw the translated function at `entry` run; 0 if it never ran. */
static u32 calls_of(u32 entry)
{
    u32 pairs[2 * MAX_COUNTED];
    u32 n = rc_call_counts(pairs, MAX_COUNTED);
    for (u32 i = 0; i < n && i < MAX_COUNTED; i++) {
        if (pairs[2 * i] == entry)
            return pairs[2 * i + 1];
    }
    return 0;
}

int run_recomp_fixture(void)
{
    Results results = {0};
    RCodeInfo info = {0};

    /* Before the real init: a successful rc_code_init fills the dispatch table. */
    RHost stale = host;
    stale.version = RC_HOST_VERSION - 1;
    check(&results, "abi-version-rejected", rc_code_init(&stale, &info) == 0);

    check(&results, "code-init", rc_code_init(&host, &info) == 1);
    check(&results, "table-size", info.count == 2);
    for (u32 i = 0; i < info.count; i++) {
        printf("{\"entry\":\"0x%08x\",\"mode\":\"%s\"}\n",
               (unsigned)info.table[i].addr, info.table[i].mode ? "thumb" : "arm");
    }

    RCtx ctx = {0};
    ctx.budget = 100;
    ctx.r[14] = RETURN_ADDRESS;
    ctx.r[0] = 35;
    rc_call(&ctx, ARM_ENTRY);
    u32 arm = ctx.r[0];
    check(&results, "arm-result", arm == 42 && ctx.r[15] == RETURN_ADDRESS);
    rc_call(&ctx, THUMB_ENTRY | THUMB_BIT);
    u32 thumb = ctx.r[0];
    check(&results, "thumb-result", thumb == 45 && ctx.r[15] == RETURN_ADDRESS);

    u32 arm_calls = calls_of(ARM_ENTRY);
    u32 thumb_calls = calls_of(THUMB_ENTRY);
    unsigned fallbacks_before_miss = fallbacks;
    check(&results, "arm-dispatched-once", arm_calls == 1);
    check(&results, "thumb-dispatched-once", thumb_calls == 1);
    check(&results, "no-fallback", fallbacks_before_miss == 0);

    rc_call(&ctx, MISSING_TARGET);
    unsigned deliberate_miss = fallbacks - fallbacks_before_miss;
    check(&results, "missing-target-counted", deliberate_miss == 1 && last_fallback == MISSING_TARGET);
    check(&results, "no-unexpected-callbacks", unexpected == 0);

    printf("{\"probe\":\"recomp-fixture-v1\",\"functions\":%u,\"arm\":%u,\"thumb\":%u,"
           "\"dispatched\":{\"arm\":%u,\"thumb\":%u},\"fallback\":%u,\"deliberate_miss\":%u,"
           "\"checks\":%u,\"failures\":%u}\n",
           (unsigned)info.count, (unsigned)arm, (unsigned)thumb, (unsigned)arm_calls,
           (unsigned)thumb_calls, fallbacks_before_miss, deliberate_miss, results.checks,
           results.failures);
    return results.failures == 0 ? 0 : 1;
}
