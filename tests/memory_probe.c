/*
 * G07: what Horizon gives to the memory contract of MH4UltimateDC's native runtime
 * (native/src/memory/host.h at 4115c4ec): Reserve 4 GiB + 64 KiB of address space without
 * committing it, Commit and Decommit page ranges inside the reservation, and pages that read zero
 * when committed again. Here the reservation is a free range of the alias region registered with
 * libnx's virtmem (bookkeeping only), and Commit/Decommit are svcMapPhysicalMemory and
 * svcUnmapPhysicalMemory. Also prints the process memory budget, which depends on how hbmenu was
 * launched (an applet, or an application through a title). Switch only. No game code.
 */
#include "memory_probe.h"

#include <inttypes.h>
#include <malloc.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <switch.h>

/* libnx's default (0) gives the heap all the memory that is left at start-up, so none would be
 * left outside it for svcMapPhysicalMemory. This probe keeps a fixed heap. */
size_t __nx_heap_size = 128 * 1024 * 1024;

#define KIB UINT64_C(1024)
#define MIB (1024 * KIB)
#define GIB (1024 * MIB)
#define RESERVATION (4 * GIB + 64 * KIB) /* native: kAddressSpaceSize + kGuardSize */
#define CHUNK (2 * MIB)
#define CHUNK_ALIGN (2 * MIB)

static u64 info(u32 id) {
    u64 value = 0;
    return R_SUCCEEDED(svcGetInfo(&value, id, CUR_PROCESS_HANDLE, 0)) ? value : 0;
}

static void print_region(const char *name, u32 address_id, u32 size_id) {
    printf("{\"region\":\"%s\",\"base\":\"0x%" PRIx64 "\",\"size_mib\":%" PRIu64 "}\n", name,
           info(address_id), info(size_id) / MIB);
}

/* The first CHUNK_ALIGN-aligned address in [start, end) with `size` unmapped bytes, or 0. */
static u64 find_unmapped(u64 start, u64 end, u64 size) {
    u64 address = start;
    while (address < end) {
        MemoryInfo block;
        u32 page_info;
        if (R_FAILED(svcQueryMemory(&block, &page_info, address)))
            return 0;
        const u64 block_end = block.addr + block.size;
        if (block.type == MemType_Unmapped) {
            const u64 base = (address + CHUNK_ALIGN - 1) & ~(CHUNK_ALIGN - 1);
            const u64 limit = block_end < end ? block_end : end;
            if (base < limit && limit - base >= size)
                return base;
        }
        if (block_end <= address)
            return 0;
        address = block_end;
    }
    return 0;
}

/* Maps CHUNK at `address`; reports the result, the change in used memory and a write/read-back. */
static bool commit(u64 address, u64 offset) {
    const u64 used_before = info(InfoType_UsedMemorySize);
    const Result rc = svcMapPhysicalMemory((void *)address, CHUNK);
    const u64 used_after = info(InfoType_UsedMemorySize);
    bool rw = false;
    if (R_SUCCEEDED(rc)) {
        volatile u32 *words = (volatile u32 *)address;
        words[0] = 0xA5A55A5Au;
        words[CHUNK / 4 - 1] = 0x5A5AA5A5u;
        rw = words[0] == 0xA5A55A5Au && words[CHUNK / 4 - 1] == 0x5A5AA5A5u;
    }
    printf("{\"commit\":{\"offset\":\"0x%" PRIx64 "\",\"rc\":\"0x%x\",\"used_delta_kib\":%" PRId64
           ",\"rw\":%s}}\n",
           offset, rc, (s64)(used_after - used_before) / (s64)KIB, rw ? "true" : "false");
    return R_SUCCEEDED(rc);
}

/* Ways to reuse memory that is already committed (the heap), with the virtmem lock held:
 * svcMapMemory shows heap pages at a stack-region address; svcSetMemoryPermission makes heap
 * pages inaccessible and back, like a reservation inside the heap. */
static void probe_heap_alternatives(void) {
    u8 *chunk = aligned_alloc(0x1000, CHUNK);
    if (!chunk) {
        printf("{\"heap_alternatives\":\"no heap chunk\"}\n");
        return;
    }
    void *window = virtmemFindStack(CHUNK, 0x1000);
    const Result map_rc = window ? svcMapMemory(window, chunk, CHUNK)
                                 : MAKERESULT(Module_Libnx, LibnxError_OutOfMemory);
    bool aliased = false;
    if (R_SUCCEEDED(map_rc)) {
        volatile u32 *view = (volatile u32 *)window;
        view[0] = 0x600D600Du;
        aliased = view[0] == 0x600D600Du;
        svcUnmapMemory(window, chunk, CHUNK);
        aliased = aliased && ((volatile u32 *)chunk)[0] == 0x600D600Du;
    }
    const Result none_rc = svcSetMemoryPermission(chunk, CHUNK, Perm_None);
    const Result rw_rc = svcSetMemoryPermission(chunk, CHUNK, Perm_Rw);
    printf("{\"heap_alternatives\":{\"map_memory_rc\":\"0x%x\",\"map_memory_aliases\":%s,"
           "\"set_perm_none_rc\":\"0x%x\",\"set_perm_rw_rc\":\"0x%x\"}}\n",
           map_rc, aliased ? "true" : "false", none_rc, rw_rc);
    free(chunk);
}

int run_memory_probe(void) {
    printf("{\"probe\":\"memory-v2\",\"applet_type\":%d}\n", (int)appletGetAppletType());
    printf("{\"loader\":{\"heap_override\":%s,\"override_mib\":%" PRIu64 "}}\n",
           envHasHeapOverride() ? "true" : "false", envGetHeapOverrideSize() / MIB);
    printf("{\"system_resource\":{\"total_kib\":%" PRIu64 ",\"used_kib\":%" PRIu64 "}}\n",
           info(InfoType_SystemResourceSizeTotal) / KIB, info(InfoType_SystemResourceSizeUsed) / KIB);
    const u64 total = info(InfoType_TotalMemorySize);
    const u64 used = info(InfoType_UsedMemorySize);
    const struct mallinfo heap = mallinfo();
    printf("{\"budget\":{\"total_mib\":%" PRIu64 ",\"used_mib\":%" PRIu64
           ",\"outside_heap_mib\":%" PRIu64 ",\"heap_arena_mib\":%u}}\n",
           total / MIB, used / MIB, (total - used) / MIB, (unsigned)(heap.arena / MIB));
    print_region("heap", InfoType_HeapRegionAddress, InfoType_HeapRegionSize);
    print_region("alias", InfoType_AliasRegionAddress, InfoType_AliasRegionSize);
    print_region("aslr", InfoType_AslrRegionAddress, InfoType_AslrRegionSize);
    print_region("stack", InfoType_StackRegionAddress, InfoType_StackRegionSize);
    printf("{\"alias_extra_mib\":%" PRIu64 "}\n", info(InfoType_AliasRegionExtraSize) / MIB);

    const u64 alias = info(InfoType_AliasRegionAddress);
    const u64 alias_end = alias + info(InfoType_AliasRegionSize);
    virtmemLock();
    const u64 base = find_unmapped(alias, alias_end, RESERVATION);
    VirtmemReservation *reservation =
        base ? virtmemAddReservation((void *)base, RESERVATION) : NULL;
    printf("{\"reserve\":{\"region\":\"alias\",\"base\":\"0x%" PRIx64 "\",\"size_kib\":%" PRIu64
           ",\"registered\":%s}}\n",
           base, RESERVATION / KIB, reservation ? "true" : "false");
    if (!reservation) {
        virtmemUnlock();
        printf("memory_probe: done\n");
        return 1;
    }

    /* Sparse commits: the start, the middle and the end of the 4 GiB. */
    const u64 offsets[] = {0, 2 * GIB, 4 * GIB - CHUNK};
    bool committed[3];
    for (int i = 0; i < 3; i++)
        committed[i] = commit(base + offsets[i], offsets[i]);

    /* Decommit and commit again: native expects the pages to read zero. */
    if (committed[0]) {
        const u64 used_before = info(InfoType_UsedMemorySize);
        const Result unmap_rc = svcUnmapPhysicalMemory((void *)base, CHUNK);
        const u64 used_after = info(InfoType_UsedMemorySize);
        committed[0] = false;
        const Result map_rc = svcMapPhysicalMemory((void *)base, CHUNK);
        bool zero = false;
        if (R_SUCCEEDED(map_rc)) {
            committed[0] = true;
            volatile u32 *words = (volatile u32 *)base;
            zero = words[0] == 0 && words[CHUNK / 4 - 1] == 0;
        }
        printf("{\"decommit\":{\"unmap_rc\":\"0x%x\",\"used_delta_kib\":%" PRId64
               ",\"remap_rc\":\"0x%x\",\"reads_zero\":%s}}\n",
               unmap_rc, (s64)(used_after - used_before) / (s64)KIB, map_rc, zero ? "true" : "false");
    }

    for (int i = 0; i < 3; i++) {
        if (committed[i])
            svcUnmapPhysicalMemory((void *)(base + offsets[i]), CHUNK);
    }
    probe_heap_alternatives();
    virtmemRemoveReservation(reservation);
    virtmemUnlock();
    printf("{\"after\":{\"used_mib\":%" PRIu64 "}}\n", info(InfoType_UsedMemorySize) / MIB);
    printf("memory_probe: done\n");
    return 0;
}
