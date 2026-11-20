#include "recomp.h"
#include <stdio.h>

extern int rc_code_init(const RHost *host, RCodeInfo *info);

static unsigned misses;

static void missing_entry(RCtx *ctx, u32 target)
{
    (void)ctx;
    fprintf(stderr, "Unexpected guest target %08x\n", (unsigned)target);
    misses++;
}

int main(void)
{
    RCodeInfo info = {0};
    RHost host = {.version = RC_HOST_VERSION, .ctx_size = sizeof(RCtx), .call = missing_entry};
    if (!rc_code_init(&host, &info) || info.count != 2)
        return 1;

    RCtx ctx = {0};
    ctx.budget = 100;
    ctx.r[14] = 0x2000;
    ctx.r[0] = 35;
    rc_call(&ctx, 0x100000);
    if (ctx.r[0] != 42 || ctx.r[15] != ctx.r[14])
        return 2;
    rc_call(&ctx, 0x100009);
    if (ctx.r[0] != 45 || ctx.r[15] != ctx.r[14] || misses)
        return 3;
    puts("recomp_probe PASS arm=42 thumb=45 fallback=0");
    return 0;
}
