#!/usr/bin/env python3
"""Generate runtime/dekopon/patches/0007-dekopon-arena-pages.patch (ADR-003 M1, S3-02).

Dekopon's fastmem arena mirrors every page of ordinary guest RAM at arena + guest address, and
leaves without a mirror the pages the GPU caches, I/O and unmapped pages. Dynarmic learns which is
which by faulting. The recompiled code cannot fault (GCC compiles it and nothing rewrites it at run
time), so this patch gives it a map instead: one byte per 4 KiB guest page, nonzero while the
arena mirrors exactly the memory that page's page table entry points to.

- MemorySystem::Impl::UpdateArenaRange keeps the map. It clears a run of pages before unmapping
  their alias, and leaves them clear if the unmap fails, so the recompiled code keeps using the
  page table. It sets them after the alias is mapped.
- Core::HorizonFastmem publishes the map next to the active arena (SetActiveArenaPages,
  ActiveArenaPages), so the backend reads it without core/memory.h changing for everyone.

One byte per page (1 MiB), not one bit: in AArch64 a byte test is the same shift, load and branch
as the page table's pointer test, and a bit test needs two more instructions, at 1.6 million
access sites in the game's code (S3-02).

The map changes only on the emulation thread: the async GPU thread queues its page table updates
(GPU::QueuePageTableUpdate) and the emulation thread applies them, where the recompiled code runs.

Reads the pinned Dekopon files from git (HEAD of the tree given), applies anchored edits and
writes a unified diff relative to the tree's root. Every anchor must occur exactly once. None of
the files is touched by 0001, 0005 or 0006.

usage: dekopon_fastmem.py <dekopon tree> <output patch>
"""
import difflib
import subprocess
import sys

EDITS = {
    "src/core/arm/dynarmic/horizon_fastmem.h": [
        ("bool IsActive();\n",
         "bool IsActive();\n"
         "\n"
         "// MH4 Genesis ADR-003 (M1): the active arena's map of guest pages, one byte per 4 KiB page,\n"
         "// nonzero while the arena mirrors exactly the memory that page's page table entry points to.\n"
         "// Code that cannot be fixed up after a fault (the recompiled CPU backend) tests it before\n"
         "// reaching guest memory through the arena. The memory system changes it on the emulation\n"
         "// thread only. nullptr while no arena is active.\n"
         "void SetActiveArenaPages(const std::uint8_t* pages);\n"
         "const std::uint8_t* ActiveArenaPages();\n"),
    ],
    "src/core/arm/dynarmic/horizon_fastmem.cpp": [
        ("std::atomic<std::size_t> g_arena_size{0};\n",
         "std::atomic<std::size_t> g_arena_size{0};\n"
         "std::atomic<const std::uint8_t*> g_arena_pages{nullptr}; // MH4 Genesis ADR-003 (M1)\n"),
        ("bool IsActive() {\n"
         "    return g_arena_size.load(std::memory_order_acquire) != 0;\n"
         "}\n",
         "bool IsActive() {\n"
         "    return g_arena_size.load(std::memory_order_acquire) != 0;\n"
         "}\n"
         "\n"
         "void SetActiveArenaPages(const std::uint8_t* pages) {\n"
         "    g_arena_pages.store(pages, std::memory_order_release);\n"
         "}\n"
         "\n"
         "const std::uint8_t* ActiveArenaPages() {\n"
         "    return g_arena_pages.load(std::memory_order_acquire);\n"
         "}\n"),
    ],
    "src/core/memory.cpp": [
        ("#include <array>\n", "#include <algorithm>\n#include <array>\n"),
        ("    std::vector<u8*> arena_shadow;\n"
         "    LogThrottle arena_log_throttle;\n",
         "    std::vector<u8*> arena_shadow;\n"
         "    // MH4 Genesis ADR-003 (M1): one byte per page, nonzero while arena_shadow[p] is a live\n"
         "    // alias of exactly what the page table points to (Core::HorizonFastmem::ActiveArenaPages).\n"
         "    std::vector<u8> arena_pages;\n"
         "    LogThrottle arena_log_throttle;\n"
         "\n"
         "    void MarkArenaPages(u32 first, u32 last, bool mirrored) {\n"
         "        std::fill(arena_pages.begin() + first, arena_pages.begin() + last,\n"
         "                  static_cast<u8>(mirrored ? 1 : 0));\n"
         "    }\n"),
        ("            if (Core::Horizon::Arena::UnmapAlias(ArenaVA(p),\n"
         "                                                 reinterpret_cast<std::uintptr_t>(cur),\n",
         "            // MH4 Genesis ADR-003 (M1): out of the recompiled code's fast path before the\n"
         "            // alias goes, and still out if the unmap fails: that code then keeps using the page\n"
         "            // table, which already points to the new memory.\n"
         "            MarkArenaPages(p, k, false);\n"
         "            if (Core::Horizon::Arena::UnmapAlias(ArenaVA(p),\n"
         "                                                 reinterpret_cast<std::uintptr_t>(cur),\n"),
        ("                for (u32 j = p; j < k; ++j) {\n"
         "                    arena_shadow[j] = des + static_cast<std::uint64_t>(j - p) * CITRA_PAGE_SIZE;\n"
         "                }\n",
         "                for (u32 j = p; j < k; ++j) {\n"
         "                    arena_shadow[j] = des + static_cast<std::uint64_t>(j - p) * CITRA_PAGE_SIZE;\n"
         "                }\n"
         "                MarkArenaPages(p, k, true); // MH4 Genesis ADR-003 (M1): mirrored now\n"),
        ("        arena_shadow.assign(PAGE_TABLE_NUM_ENTRIES, nullptr);\n",
         "        arena_shadow.assign(PAGE_TABLE_NUM_ENTRIES, nullptr);\n"
         "        arena_pages.assign(PAGE_TABLE_NUM_ENTRIES, 0);\n"),
        ("        Core::HorizonFastmem::SetActiveArena(reinterpret_cast<std::uintptr_t>(base), ARENA_SIZE);\n",
         "        Core::HorizonFastmem::SetActiveArena(reinterpret_cast<std::uintptr_t>(base), ARENA_SIZE);\n"
         "        Core::HorizonFastmem::SetActiveArenaPages(arena_pages.data());\n"),
        ("        Core::HorizonFastmem::SetActiveArena(0, 0);\n",
         "        Core::HorizonFastmem::SetActiveArena(0, 0);\n"
         "        // MH4 Genesis ADR-003 (M1): nothing mirrored any more.\n"
         "        Core::HorizonFastmem::SetActiveArenaPages(nullptr);\n"
         "        std::fill(arena_pages.begin(), arena_pages.end(), static_cast<u8>(0));\n"),
    ],
}


def pinned(tree, path):
    """The file as the pinned Dekopon commit has it."""
    return subprocess.run(["git", "-C", tree, "show", f"HEAD:{path}"], check=True,
                          capture_output=True, text=True).stdout


def apply(path, text):
    """The text with this patch's edits for path applied."""
    for old, new in EDITS[path]:
        count = text.count(old)
        if count != 1:
            sys.exit(f"{path}: 0007 anchor found {count} times:\n{old}")
        text = text.replace(old, new)
    return text


def main():
    tree, out_path = sys.argv[1], sys.argv[2]
    out = []
    for path in EDITS:
        original = pinned(tree, path)
        out.extend(difflib.unified_diff(original.splitlines(keepends=True),
                                        apply(path, original).splitlines(keepends=True),
                                        fromfile=f"a/{path}", tofile=f"b/{path}"))
    with open(out_path, "w", newline="\n") as f:
        f.writelines(out)
    print(f"wrote {out_path}: {len(out)} lines")


if __name__ == "__main__":
    main()
