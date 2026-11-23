#!/usr/bin/env python3
"""Generate runtime/dekopon/patches/0006-dekopon-gpu-sync.patch (ADR-002, S2-23).

The definitive changes to Dekopon's GPU synchronization that ADR-002 accepts. Unlike 0005 they do
not depend on the profiler, so every build of the hybrid applies them. They are added one step at
a time, each verified on the console:

- Step 1: RendererVulkan::SwapBuffers submits a VBlank that brought no new frame with
  Scheduler::Flush instead of Scheduler::Finish, as the presenting path does. Finish made the GPU
  thread wait for the whole GPU on every repeated VBlank (E33).
- Step 2 lives in runtime/dekopon/mh4g_runtime.cpp (the async GPU thread on by default).
- Step 3, coherence (C1 reinforced): a grow-only set of the guest physical memory the GPU wrote.
  RasterizerCache::InvalidateRegion adds every region it marks as GPU-owned (draws through
  FramebufferHelper, fills, texture copies and display transfers, all before their interrupt), and
  GPU::Execute adds the destination of every GSP fill and transfer before queueing it. With the
  async GPU thread busy, GPU::FlushRegion returns at once for a read that does not touch the set:
  the cache's dirty regions are part of it, so there is nothing to wait for or download. The read
  counts as the zone "GPU/Flush skipped".
- S2-24: with async shader compilation, draws of up to 6 vertices (fullscreen and lighting
  passes) still wait for their pipeline, as Azahar does off Switch. Dekopon skipped every draw on
  Switch, which left large parts of the screen dark for a moment in new areas (E43). Without async
  shader compilation every draw waits, as before.
- S3-03: GPU::SetBufferSwap notes the end of each game frame (NoteGameFrame, a ring of steady_clock
  times), so the hybrid can print frame intervals for level 7 of the plan. One clock read per
  game frame.

Reads the pinned Dekopon files from git (HEAD of the tree given), applies anchored edits and
writes a unified diff relative to the tree's root. Every anchor must occur exactly once.
tools/dekopon_zones.py builds 0005 on top of these edits. None of the files is touched by 0001.

usage: dekopon_gpu_sync.py <dekopon tree> <output patch>
"""
import difflib
import subprocess
import sys

GPU_WRITTEN_DECL = '''// MH4 Genesis ADR-002: the guest physical memory the GPU has written (render targets, fills,
// texture copies and display transfers). The rasterizer cache and GSP's command handler add to it,
// and it only grows. GPU::FlushRegion skips waiting for the busy async GPU thread when a read does
// not touch it.
void NoteGpuWrite(PAddr addr, u32 size);
[[nodiscard]] bool GpuWrote(PAddr addr, u32 size);

struct GpuWrittenStats {
    std::size_t intervals;
    u64 bytes;
};
[[nodiscard]] GpuWrittenStats GetGpuWrittenStats();

// MH4 Genesis S3-03: when each game frame ended (the top screen's buffer swap), in steady_clock
// nanoseconds, for the hybrid's frame time report (level 7 of the plan). GPU::SetBufferSwap notes
// them on the emulation thread, which is also the one that reads them. The ring keeps the last 1024.
void NoteGameFrame();

struct GameFrames {
    u64 count;          // frames noted so far
    u64 end_ns[1024];   // the end of frame i is end_ns[i % 1024]
};
[[nodiscard]] const GameFrames& GetGameFrames();

} // namespace VideoCore
'''

GPU_WRITTEN_IMPL = '''
// MH4 Genesis ADR-002: the memory the GPU has written, see NoteGpuWrite.
namespace {
std::mutex g_gpu_written_mutex;
boost::icl::interval_set<PAddr> g_gpu_written;
} // Anonymous namespace

void NoteGpuWrite(PAddr addr, u32 size) {
    if (size == 0) {
        return;
    }
    // Every draw notes its render targets, almost always the same ones (E38). The set only grows,
    // so a region this thread already noted is still in it: the repeats return without the lock.
    struct Noted {
        PAddr addr;
        u32 size;
    };
    thread_local std::array<Noted, 8> recent{};
    thread_local std::size_t next = 0;
    for (const Noted& noted : recent) {
        if (noted.addr == addr && noted.size == size) {
            return;
        }
    }
    const auto interval = boost::icl::interval<PAddr>::right_open(addr, addr + size);
    {
        std::scoped_lock lock{g_gpu_written_mutex};
        if (!boost::icl::contains(g_gpu_written, interval)) {
            g_gpu_written.add(interval);
        }
    }
    recent[next] = {addr, size};
    next = (next + 1) % recent.size();
}

bool GpuWrote(PAddr addr, u32 size) {
    if (size == 0) {
        return false;
    }
    const auto interval = boost::icl::interval<PAddr>::right_open(addr, addr + size);
    std::scoped_lock lock{g_gpu_written_mutex};
    return boost::icl::intersects(g_gpu_written, interval);
}

GpuWrittenStats GetGpuWrittenStats() {
    std::scoped_lock lock{g_gpu_written_mutex};
    return {g_gpu_written.iterative_size(), static_cast<u64>(boost::icl::length(g_gpu_written))};
}

// MH4 Genesis S3-03: the end of each game frame, see NoteGameFrame.
namespace {
GameFrames g_game_frames{};
} // Anonymous namespace

void NoteGameFrame() {
    const auto now = std::chrono::steady_clock::now().time_since_epoch();
    g_game_frames.end_ns[g_game_frames.count % std::size(g_game_frames.end_ns)] =
        static_cast<u64>(std::chrono::duration_cast<std::chrono::nanoseconds>(now).count());
    ++g_game_frames.count;
}

const GameFrames& GetGameFrames() {
    return g_game_frames;
}

'''

TRANSFER_SPAN = '''
namespace {

// MH4 Genesis ADR-002: the bytes a GSP transfer can write from its output address, published
// before it is queued. A texture copy writes its size plus the output gap after each line, as the
// software blitter does; a display transfer at most 4 bytes per output pixel.
u32 TransferOutputSpan(const Pica::DisplayTransferConfig& config) {
    if (config.is_texture_copy) {
        const u32 size = config.texture_copy.size & ~0xFu;
        const u32 gap = config.texture_copy.output_gap * 16;
        const u32 width = config.texture_copy.output_width * 16;
        if (gap == 0 || width == 0) {
            return size;
        }
        return (size + width - 1) / width * (width + gap);
    }
    return config.output_width * config.output_height * 4;
}

u32 FillSpan(u32 start, u32 end) {
    return end > start ? end - start : 0;
}

} // Anonymous namespace

'''

EDITS = {
    "src/video_core/gpu_thread.h": [
        ("} // namespace VideoCore\n", GPU_WRITTEN_DECL),
    ],
    "src/video_core/gpu_thread.cpp": [
        ('#include "video_core/gpu_thread.h"\n',
         '#include "video_core/gpu_thread.h"\n'
         '\n'
         '#include <chrono>\n'
         '#include <iterator>\n'
         '#include <mutex>\n'
         '#include <boost/icl/interval_set.hpp>\n'),
        ("void GPUThread::WaitIdle() {\n",
         GPU_WRITTEN_IMPL.lstrip("\n") + "void GPUThread::WaitIdle() {\n"),
    ],
    "src/video_core/rasterizer_cache/rasterizer_cache.h": [
        ('#include "video_core/custom_textures/custom_tex_manager.h"\n',
         '#include "video_core/custom_textures/custom_tex_manager.h"\n'
         '#include "video_core/gpu_thread.h"\n'),
        ("    if (region_owner_id) {\n"
         "        dirty_regions.set({invalid_interval, region_owner_id});\n",
         "    if (region_owner_id) {\n"
         "        dirty_regions.set({invalid_interval, region_owner_id});\n"
         "        VideoCore::NoteGpuWrite(addr, size); // MH4 Genesis ADR-002\n"),
    ],
    "src/video_core/gpu.cpp": [
        ('#include "video_core/video_core.h"\n\nnamespace VideoCore {\n',
         '#include "video_core/video_core.h"\n'
         '\n'
         '// MH4 Genesis ADR-002: reads that skipped FlushRegion because the GPU never wrote there.\n'
         'MICROPROFILE_DEFINE(GPU_FlushSkipped, "GPU", "Flush skipped", MP_RGB(100, 255, 100));\n'
         '\n'
         'namespace VideoCore {\n'),
        ("constexpr VAddr VADDR_GPU = 0x1EF00000;\n",
         "constexpr VAddr VADDR_GPU = 0x1EF00000;\n" + TRANSFER_SPAN.rstrip("\n") + "\n"),
        ("// The CPU is about to read what the GPU produced, so the queue has to drain either way.\n"
         "void GPU::FlushRegion(PAddr addr, u32 size) {\n"
         "    SyncGpuThread();\n",
         "// The CPU is about to read what the GPU produced. MH4 Genesis ADR-002: with the async GPU\n"
         "// thread busy, a read of memory the GPU never wrote has nothing to wait for or to download\n"
         "// (the cache's dirty regions are part of what it wrote), so only those reads drain the queue.\n"
         "void GPU::FlushRegion(PAddr addr, u32 size) {\n"
         "    if (impl->gpu_thread && !impl->gpu_thread->IsCurrent() && !impl->gpu_thread->IsIdle() &&\n"
         "        !GpuWrote(addr, size)) {\n"
         "        MICROPROFILE_SCOPE(GPU_FlushSkipped);\n"
         "        return;\n"
         "    }\n"
         "    SyncGpuThread();\n"),
        ("        impl->system.perf_stats->EndGameFrame();\n",
         "        impl->system.perf_stats->EndGameFrame();\n"
         "        NoteGameFrame(); // MH4 Genesis S3-03\n"),
        ("            memfill[0].control = params.control1;\n",
         "            memfill[0].control = params.control1;\n"
         "            NoteGpuWrite(memfill[0].GetStartAddress(), // MH4 Genesis ADR-002\n"
         "                         FillSpan(memfill[0].GetStartAddress(), memfill[0].GetEndAddress()));\n"),
        ("            memfill[1].control = params.control2;\n",
         "            memfill[1].control = params.control2;\n"
         "            NoteGpuWrite(memfill[1].GetStartAddress(), // MH4 Genesis ADR-002\n"
         "                         FillSpan(memfill[1].GetStartAddress(), memfill[1].GetEndAddress()));\n"),
        ("        display_transfer.flags = params.flags;\n"
         "        display_transfer.trigger.Assign(1);\n",
         "        display_transfer.flags = params.flags;\n"
         "        display_transfer.trigger.Assign(1);\n"
         "        NoteGpuWrite(display_transfer.GetPhysicalOutputAddress(), // MH4 Genesis ADR-002\n"
         "                     TransferOutputSpan(display_transfer));\n"),
        ("        texture_copy.flags = params.flags;\n"
         "        texture_copy.trigger.Assign(1);\n",
         "        texture_copy.flags = params.flags;\n"
         "        texture_copy.trigger.Assign(1);\n"
         "        NoteGpuWrite(texture_copy.GetPhysicalOutputAddress(), // MH4 Genesis ADR-002\n"
         "                     TransferOutputSpan(texture_copy));\n"),
    ],
    "src/video_core/renderer_vulkan/vk_rasterizer.cpp": [
        ("bool ShouldWaitForPipelineBuild(bool async_shaders, [[maybe_unused]] u32 num_vertices) {\n"
         "#ifdef __SWITCH__\n"
         "    return !async_shaders;\n"
         "#else\n"
         "    return !async_shaders || num_vertices <= 6;\n"
         "#endif\n"
         "}\n",
         "bool ShouldWaitForPipelineBuild(bool async_shaders, u32 num_vertices) {\n"
         "    // MH4 Genesis S2-24: with async shaders, draws of up to 6 vertices (fullscreen and\n"
         "    // lighting passes) still wait for their pipeline, as Azahar does off Switch. Skipping them\n"
         "    // left large parts of the screen dark for a moment in new areas (E43).\n"
         "    return !async_shaders || num_vertices <= 6;\n"
         "}\n"),
    ],
    "src/video_core/renderer_vulkan/renderer_vulkan.cpp": [
        ("    if (!screenRendered) {\n"
         "        scheduler.Finish();\n"
         "    }\n",
         "    if (!screenRendered) {\n"
         "        // MH4 Genesis ADR-002: submit without waiting for the GPU, as the presenting path\n"
         "        // does. Finish here made the GPU thread wait for the whole GPU on every VBlank that\n"
         "        // repeated a frame (E33).\n"
         "        scheduler.Flush();\n"
         "    }\n"),
    ],
}


def pinned(tree, path):
    """The file as the pinned Dekopon commit has it."""
    return subprocess.run(["git", "-C", tree, "show", f"HEAD:{path}"], check=True,
                          capture_output=True, text=True).stdout


def apply(path, text):
    """The text with this patch's edits for path applied (unchanged for other files)."""
    for old, new in EDITS.get(path, []):
        count = text.count(old)
        if count != 1:
            sys.exit(f"{path}: 0006 anchor found {count} times:\n{old}")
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
