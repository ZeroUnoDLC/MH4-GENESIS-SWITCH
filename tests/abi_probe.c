#include "abi_probe.h"

#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

/* Synthetic fixture with its own address space and two callable entry points. */
#define GUEST_BASE UINT32_C(0xfffffff0)
#define ARM_ENTRY UINT32_C(0x1000)
#define THUMB_ENTRY UINT32_C(0x1011)

typedef struct {
    uint32_t r[16];
    uint8_t memory[16];
} Guest;

static bool word_offset(const Guest *guest, uint32_t address, size_t *offset)
{
    if (address < GUEST_BASE)
        return false;
    uint32_t relative = address - GUEST_BASE;
    if (relative > sizeof(guest->memory) - sizeof(uint32_t))
        return false;
    *offset = relative;
    return true;
}

static bool store_word(Guest *guest, uint32_t address, uint32_t value)
{
    size_t offset;
    if (!word_offset(guest, address, &offset))
        return false;
    for (unsigned i = 0; i < 4; i++)
        guest->memory[offset + i] = (uint8_t)(value >> (8 * i));
    return true;
}

static bool load_word(const Guest *guest, uint32_t address, uint32_t *result)
{
    size_t offset;
    if (!word_offset(guest, address, &offset))
        return false;
    uint32_t value = 0;
    for (unsigned i = 0; i < 4; i++)
        value |= (uint32_t)guest->memory[offset + i] << (8 * i);
    *result = value;
    return true;
}

static bool dispatch(Guest *guest, uint32_t tagged_pc)
{
    switch (tagged_pc) {
    case ARM_ENTRY:
        guest->r[0] += guest->r[1];
        return true;
    case THUMB_ENTRY:
        guest->r[0] ^= guest->r[2];
        return true;
    default:
        return false;
    }
}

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

int run_abi_probe(void)
{
    Guest guest = {0};
    Results results = {0};
    uint32_t value = 0;
    const uint32_t word = UINT32_C(0xa1b2c3d4);
    const uint8_t layout[] = {0, 0xd4, 0xc3, 0xb2, 0xa1, 0};
    check(&results, "unaligned-store", store_word(&guest, GUEST_BASE + 1, word));
    check(&results, "little-endian-layout", memcmp(guest.memory, layout, sizeof(layout)) == 0);
    check(&results, "unaligned-load", load_word(&guest, GUEST_BASE + 1, &value) && value == word);
    check(&results, "last-word-store", store_word(&guest, UINT32_MAX - 3, 7));
    check(&results, "last-word-load", load_word(&guest, UINT32_MAX - 3, &value) && value == 7);
    uint8_t snapshot[sizeof(guest.memory)];
    memcpy(snapshot, guest.memory, sizeof(snapshot));
    check(&results, "cross-boundary-store", !store_word(&guest, UINT32_MAX - 2, 9));
    check(&results, "failed-store-atomic", memcmp(guest.memory, snapshot, sizeof(snapshot)) == 0);
    check(&results, "cross-boundary-load", !load_word(&guest, UINT32_MAX, &value) && value == 7);
    check(&results, "below-base", !load_word(&guest, GUEST_BASE - 1, &value));
    check(&results, "zero-address", !load_word(&guest, 0, &value));

    guest.r[0] = UINT32_MAX;
    guest.r[1] = 2;
    guest.r[2] = 3;
    check(&results, "arm-add-wrap", dispatch(&guest, ARM_ENTRY) && guest.r[0] == 1);
    check(&results, "thumb-xor", dispatch(&guest, THUMB_ENTRY) && guest.r[0] == 2);
    check(&results, "wrong-mode", !dispatch(&guest, THUMB_ENTRY & ~UINT32_C(1)));
    check(&results, "unknown-target", !dispatch(&guest, UINT32_C(0x2000)) && guest.r[0] == 2);

    printf("{\"probe\":\"guest-abi-v1\",\"checks\":%u,\"failures\":%u}\n",
           results.checks, results.failures);
    return results.failures == 0 ? 0 : 1;
}
