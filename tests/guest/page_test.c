/* MH4 Genesis G06b: memory accesses that cross a 4 KiB page, for comparing CPU backends under
 * Azahar's kernel. Under RC_PAGED (upstream's recomp.h) every access that crosses a page goes
 * through the runtime's slow path (ARM_Recomp::SlowRead/SlowWrite); word-aligned multi-word
 * accesses translate the page of each word separately. Each access uses an exact instruction
 * (naked functions), whatever the compiler would choose. Results go out through
 * svcOutputDebugString; a backend is correct when its output matches Azahar's JIT.
 *
 * Built by tools/build_guest.py with upstream's toolchain for port tests. No game code. */
#include "svc.h"

/* Two pages; EDGE is the first byte of the second one. */
static u8 pages[0x2000] __attribute__((aligned(0x1000)));
#define EDGE (pages + 0x1000)

/* ── exact instructions ──────────────────────────────────────────────────────────── */
NAKED u32 ldr32(const u8 *p) { __asm__ volatile("ldr r0, [r0]\n bx lr"); }
NAKED u32 ldrh16(const u8 *p) { __asm__ volatile("ldrh r0, [r0]\n bx lr"); }
NAKED u32 ldrsh16(const u8 *p) { __asm__ volatile("ldrsh r0, [r0]\n bx lr"); }
NAKED void str32(u8 *p, u32 v) { __asm__ volatile("str r1, [r0]\n bx lr"); }
NAKED void strh16(u8 *p, u32 v) { __asm__ volatile("strh r1, [r0]\n bx lr"); }
/* p word aligned: the two words in r0 (low) and r1 (high) */
NAKED u64 ldrd64(const u8 *p) { __asm__ volatile("ldrd r2, r3, [r0]\n mov r0, r2\n mov r1, r3\n bx lr"); }
NAKED void strd64(u8 *p, u32 lo, u32 hi) { __asm__ volatile("mov r3, r2\n mov r2, r1\n strd r2, r3, [r0]\n bx lr"); }
/* three words, folded into one so that order and value both count */
NAKED u32 ldm3(const u8 *p) {
    __asm__ volatile("ldmia r0, {r1, r2, r3}\n eor r0, r1, r2, ror #8\n eor r0, r0, r3, ror #16\n bx lr");
}
NAKED void stm3(u8 *p, u32 a, u32 b, u32 c) { __asm__ volatile("stmia r0, {r1, r2, r3}\n bx lr"); }
NAKED u64 vldr64(const u8 *p) { __asm__ volatile("vldr d0, [r0]\n vmov r0, r1, d0\n bx lr"); }
NAKED void vstr64(u8 *p, u32 lo, u32 hi) { __asm__ volatile("vmov d0, r1, r2\n vstr d0, [r0]\n bx lr"); }

/* A word read back one byte at a time (p word aligned, inside one page). */
static u32 bytes_at(const volatile u8 *p) {
    return (u32)p[0] | (u32)p[1] << 8 | (u32)p[2] << 16 | (u32)p[3] << 24;
}

/* The 16 bytes around the edge, as four words. */
static void print_around_edge(const char *label) {
    for (s32 off = -8; off < 8; off += 4) print_hex(label, bytes_at(EDGE + off));
}

static void fill_around_edge(void) {
    for (s32 i = -16; i < 16; i++) ((volatile u8 *)EDGE)[i] = (u8)(0xB0 + i);
}

void _start(void) __attribute__((section(".text.start")));
void _start(void) {
    print("page_test: start");
    print_hex("edge offset", (u32)EDGE & 0xFFF);

    /* loads across the edge: 3+1, 2+2 and 1+3 bytes, then halfwords */
    fill_around_edge();
    print_hex("ldr -3", ldr32(EDGE - 3));
    print_hex("ldr -2", ldr32(EDGE - 2));
    print_hex("ldr -1", ldr32(EDGE - 1));
    print_hex("ldrh -1", ldrh16(EDGE - 1));
    print_hex("ldrsh -1", ldrsh16(EDGE - 1));
    u64 d = ldrd64(EDGE - 4);
    print_hex("ldrd lo", (u32)d);
    print_hex("ldrd hi", (u32)(d >> 32));
    print_hex("ldm -8", ldm3(EDGE - 8));
    u64 v = vldr64(EDGE - 4);
    print_hex("vldr lo", (u32)v);
    print_hex("vldr hi", (u32)(v >> 32));

    /* stores across the edge, read back byte by byte */
    fill_around_edge();
    str32(EDGE - 3, 0x11223344u);
    str32(EDGE - 1, 0x55667788u);
    print_around_edge("str");
    fill_around_edge();
    str32(EDGE - 2, 0x99AABBCCu);
    strh16(EDGE - 5, 0xDDEEu);
    strh16(EDGE + 3, 0x0F1Eu);
    print_around_edge("str/strh");
    fill_around_edge();
    strd64(EDGE - 4, 0xCAFEBABEu, 0xDEADBEEFu);
    print_around_edge("strd");
    fill_around_edge();
    stm3(EDGE - 8, 0x01020304u, 0x05060708u, 0x090A0B0Cu);
    print_around_edge("stm");
    fill_around_edge();
    vstr64(EDGE - 4, 0x3FF00000u, 0x40490FDBu);
    print_around_edge("vstr");

    print("page_test: done");
    svcExitProcess();
}
