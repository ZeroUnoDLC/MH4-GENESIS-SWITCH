#!/usr/bin/env python3
"""Generate runtime/dekopon/patches/0005-dekopon-gpu-zones.patch (S2-15, S2-17).

Reads the pinned Dekopon files from git (HEAD of the tree given), applies anchored edits and
writes a unified diff relative to the tree's root. Every anchor must occur exactly once. The
edits only add code under Dekopon's zone profiler (DEKOPON_PROFILING, ENABLE_ZONE_PROFILER=ON):

- S2-15: zones for the wait on the real GPU, the wait on the async GPU thread and four parts of
  RasterizerVulkan::Draw, and the zone report on stdout for nxlink.
- S2-17: every wait on the async GPU thread that has to block records the host call stack and
  what the caller was doing (a memory flush and its guest physical range, or a register read).
  Every 10 s the stacks that waited longest go to stdout as `mh4g-wait` lines with raw return
  addresses; tools/wait_report.py resolves them with the ELF's symbols.
- S2-18, ceiling experiment only: with VideoCore::mh4g_flush_no_wait set (mh4g_runtime's
  --flush-no-wait), a CPU read of at most 8 bytes skips GPU::FlushRegion's drain and flush while
  the async GPU thread is busy, and counts as the zone "GPU/Flush skipped". A read of memory the
  GPU wrote would then see stale data, which is why this stays in the profiler build.
- S2-19, experiment only: with VideoCore::mh4g_no_vsync set (mh4g_runtime's --no-vsync), the
  Vulkan swapchain picks its present mode as if VSync were off, without touching the user's
  setting (Dekopon reads it every frame and saves it when a menu closes). Every present mode
  chosen is printed as `mh4g: present mode`.

The patch touches none of the files of 0001, so tools/g06_hybrid.sh can reset its files to the
pinned commit and apply a new version over an old one.

usage: dekopon_zones.py <dekopon tree> <output patch>
"""
import difflib
import subprocess
import sys

TREE, OUT = sys.argv[1], sys.argv[2]

WAIT_REPORT = r'''
#ifdef DEKOPON_PROFILING
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <mutex>
#include <unwind.h>

// MH4 Genesis S2-17: who blocks on the async GPU thread. Each wait that has to block records the
// host return addresses and the reason the caller noted (VideoCore::NoteWaitReason). Every 10 s
// the stacks that waited longest go to stdout; tools/wait_report.py resolves the addresses.
namespace {

constexpr std::size_t WaitDepth = 24;
constexpr std::size_t WaitSlots = 64;
constexpr std::size_t WaitPrinted = 8;
constexpr auto WaitInterval = std::chrono::seconds(10);

struct WaitReasonState {
    u32 kind;
    u32 addr;
    u32 size;
};

struct WaitStack {
    std::array<std::uintptr_t, WaitDepth> frames;
    std::size_t depth;
    u32 kind;
    u64 count;
    double ms;
    u32 addr_min;
    u32 addr_end;
};

thread_local WaitReasonState t_wait_reason{};

std::mutex g_wait_mutex;
std::array<WaitStack, WaitSlots> g_wait_stacks{};
std::size_t g_wait_used = 0;
u64 g_wait_dropped = 0;
std::chrono::steady_clock::time_point g_wait_since{};

struct FrameCollector {
    std::array<std::uintptr_t, WaitDepth>* frames;
    std::size_t depth;
};

_Unwind_Reason_Code CollectFrame(_Unwind_Context* context, void* arg) {
    auto* collector = static_cast<FrameCollector*>(arg);
    const std::uintptr_t ip = _Unwind_GetIP(context);
    if (ip == 0 || collector->depth == collector->frames->size()) {
        return _URC_END_OF_STACK;
    }
    (*collector->frames)[collector->depth++] = ip;
    return _URC_NO_REASON;
}

// Called with g_wait_mutex held.
void PrintWaits(std::chrono::steady_clock::time_point now) {
    std::sort(g_wait_stacks.begin(), g_wait_stacks.begin() + g_wait_used,
              [](const WaitStack& a, const WaitStack& b) { return a.ms > b.ms; });
    u64 waits = 0;
    double ms = 0;
    for (std::size_t i = 0; i < g_wait_used; ++i) {
        waits += g_wait_stacks[i].count;
        ms += g_wait_stacks[i].ms;
    }
    static constexpr const char* Kinds[] = {"other", "flush", "flush+invalidate", "reg-read"};
    std::printf("mh4g-waits over %.1f s: %llu waits, %.2f ms, %zu stacks, %llu dropped\n",
                std::chrono::duration<double>(now - g_wait_since).count(),
                static_cast<unsigned long long>(waits), ms, g_wait_used,
                static_cast<unsigned long long>(g_wait_dropped));
    for (std::size_t i = 0; i < std::min(g_wait_used, WaitPrinted); ++i) {
        const WaitStack& stack = g_wait_stacks[i];
        std::printf("mh4g-wait %zu: %llu waits %.2f ms %s", i + 1,
                    static_cast<unsigned long long>(stack.count), stack.ms,
                    Kinds[stack.kind < 4 ? stack.kind : 0]);
        if (stack.kind != 0) {
            std::printf(" range=%08x-%08x", stack.addr_min, stack.addr_end);
        }
        std::printf(" stack");
        for (std::size_t f = 0; f < stack.depth; ++f) {
            std::printf(" %llx", static_cast<unsigned long long>(stack.frames[f]));
        }
        std::printf("\n");
    }
    std::fflush(stdout);
    g_wait_used = 0;
    g_wait_dropped = 0;
    g_wait_since = now;
}

void RecordWait(const std::array<std::uintptr_t, WaitDepth>& frames, std::size_t depth,
                double ms) {
    const auto now = std::chrono::steady_clock::now();
    const WaitReasonState reason = t_wait_reason;
    std::scoped_lock lock{g_wait_mutex};
    if (g_wait_since == std::chrono::steady_clock::time_point{}) {
        g_wait_since = now;
    }
    WaitStack* slot = nullptr;
    for (std::size_t i = 0; i < g_wait_used; ++i) {
        WaitStack& stack = g_wait_stacks[i];
        if (stack.depth == depth && stack.kind == reason.kind &&
            std::equal(frames.begin(), frames.begin() + depth, stack.frames.begin())) {
            slot = &stack;
            break;
        }
    }
    if (slot == nullptr && g_wait_used < WaitSlots) {
        slot = &g_wait_stacks[g_wait_used++];
        *slot = WaitStack{frames, depth, reason.kind, 0, 0.0, UINT32_MAX, 0};
    }
    if (slot == nullptr) {
        ++g_wait_dropped;
    } else {
        ++slot->count;
        slot->ms += ms;
        if (reason.kind != 0) {
            slot->addr_min = std::min(slot->addr_min, reason.addr);
            slot->addr_end = std::max(slot->addr_end, reason.addr + reason.size);
        }
    }
    if (now - g_wait_since >= WaitInterval) {
        PrintWaits(now);
    }
}

// Records the enclosing wait when it goes out of scope, whichever way WaitForFence returns.
struct WaitRecord {
    std::array<std::uintptr_t, WaitDepth> frames{};
    std::size_t depth{};
    std::chrono::steady_clock::time_point start{};

    WaitRecord() {
        FrameCollector collector{&frames, 0};
        _Unwind_Backtrace(CollectFrame, &collector);
        depth = collector.depth;
        start = std::chrono::steady_clock::now();
    }
    ~WaitRecord() {
        RecordWait(frames, depth,
                   std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() -
                                                             start)
                       .count());
    }
};

} // namespace
#endif
'''

WAIT_REASON_DECL = '''#ifdef DEKOPON_PROFILING
// MH4 Genesis S2-17: what the calling thread is about to wait for, so that a wait on the async
// GPU thread that blocks can be reported with it. kind: 1 memory flush, 2 flush and invalidate,
// 3 register read (addr and size are the guest physical range, or the register's address and 4);
// 0 clears it.
void NoteWaitReason(u32 kind, u32 addr, u32 size);

struct WaitReason {
    WaitReason(u32 kind, u32 addr, u32 size) {
        NoteWaitReason(kind, addr, size);
    }
    ~WaitReason() {
        NoteWaitReason(0, 0, 0);
    }
};
#define MH4G_WAIT_REASON(kind, addr, size)                                                         \\
    const ::VideoCore::WaitReason mh4g_wait_reason{kind, addr, size}

// MH4 Genesis S2-18, ceiling experiment only (mh4g_runtime's --flush-no-wait): CPU reads of at most
// 8 bytes skip GPU::FlushRegion's drain and flush while the async GPU thread is busy. A read of
// memory the GPU wrote would see stale data.
inline std::atomic_bool mh4g_flush_no_wait{false};

// MH4 Genesis S2-19, experiment only (mh4g_runtime's --no-vsync): the Vulkan swapchain behaves as
// if VSync were off (immediate or mailbox present mode), without touching the user's setting.
inline std::atomic_bool mh4g_no_vsync{false};
#else
#define MH4G_WAIT_REASON(kind, addr, size) static_cast<void>(0)
#endif

} // namespace VideoCore
'''

EDITS = {
    "src/video_core/renderer_vulkan/vk_scheduler.cpp": [
        ('MICROPROFILE_DEFINE(Vulkan_Submit, "Vulkan", "Submit Exectution", MP_RGB(255, 192, 255));\n',
         'MICROPROFILE_DEFINE(Vulkan_Submit, "Vulkan", "Submit Exectution", MP_RGB(255, 192, 255));\n'
         '// MH4 Genesis S2-15: time the CPU spends waiting for the GPU to finish a submission.\n'
         'MICROPROFILE_DEFINE(Vulkan_WaitGPU, "Vulkan", "Wait for GPU", MP_RGB(255, 128, 128));\n'),
        ("void Scheduler::Wait(u64 tick) {\n",
         "void Scheduler::Wait(u64 tick) {\n"
         "    MICROPROFILE_SCOPE(Vulkan_WaitGPU);\n"),
    ],
    "src/video_core/gpu_thread.h": [
        ("} // namespace VideoCore\n", WAIT_REASON_DECL),
    ],
    "src/video_core/gpu_thread.cpp": [
        ('#include "common/logging/log.h"\n',
         '#include "common/logging/log.h"\n'
         '#include "common/microprofile.h"\n'),
        ('#include "video_core/gpu_thread.h"\n',
         '#include "video_core/gpu_thread.h"\n'
         '\n'
         '// MH4 Genesis S2-15: time a caller waits for the async GPU thread to reach a fence.\n'
         'MICROPROFILE_DEFINE(GPU_WaitThread, "GPU", "Wait for GPU thread", MP_RGB(255, 100, 100));\n'
         + WAIT_REPORT),
        ("void GPUThread::WaitIdle() {\n",
         "#ifdef DEKOPON_PROFILING\n"
         "void NoteWaitReason(u32 kind, u32 addr, u32 size) {\n"
         "    t_wait_reason = {kind, addr, size};\n"
         "}\n"
         "#endif\n"
         "\n"
         "void GPUThread::WaitIdle() {\n"),
        ("void GPUThread::WaitForFence(u64 target) {\n"
         "    if (IsCurrent() || fence_completed.load(std::memory_order_acquire) >= target) {\n"
         "        return;\n"
         "    }\n",
         "void GPUThread::WaitForFence(u64 target) {\n"
         "    if (IsCurrent() || fence_completed.load(std::memory_order_acquire) >= target) {\n"
         "        return;\n"
         "    }\n"
         "    MICROPROFILE_SCOPE(GPU_WaitThread);\n"
         "#ifdef DEKOPON_PROFILING\n"
         "    const WaitRecord wait_record;\n"
         "#endif\n"),
    ],
    "src/video_core/gpu.cpp": [
        ('#include "video_core/video_core.h"\n\nnamespace VideoCore {\n',
         '#include "video_core/video_core.h"\n'
         '\n'
         '// MH4 Genesis S2-18: reads that skipped FlushRegion (see mh4g_flush_no_wait).\n'
         'MICROPROFILE_DEFINE(GPU_FlushSkipped, "GPU", "Flush skipped", MP_RGB(100, 255, 100));\n'
         '\n'
         'namespace VideoCore {\n'),
        ("void GPU::FlushRegion(PAddr addr, u32 size) {\n    SyncGpuThread();\n",
         "void GPU::FlushRegion(PAddr addr, u32 size) {\n"
         "    MH4G_WAIT_REASON(1, addr, size); // MH4 Genesis S2-17\n"
         "#ifdef DEKOPON_PROFILING\n"
         "    // MH4 Genesis S2-18, ceiling experiment only: see mh4g_flush_no_wait.\n"
         "    if (size <= 8 && mh4g_flush_no_wait.load(std::memory_order_relaxed) &&\n"
         "        impl->gpu_thread && !impl->gpu_thread->IsCurrent() && !impl->gpu_thread->IsIdle()) {\n"
         "        MICROPROFILE_SCOPE(GPU_FlushSkipped);\n"
         "        return;\n"
         "    }\n"
         "#endif\n"
         "    SyncGpuThread();\n"),
        ("void GPU::FlushAndInvalidateRegion(PAddr addr, u32 size) {\n    SyncGpuThread();\n",
         "void GPU::FlushAndInvalidateRegion(PAddr addr, u32 size) {\n"
         "    MH4G_WAIT_REASON(2, addr, size); // MH4 Genesis S2-17\n"
         "    SyncGpuThread();\n"),
        ("u32 GPU::ReadReg(VAddr addr) {\n    SyncGpuThread();\n",
         "u32 GPU::ReadReg(VAddr addr) {\n"
         "    MH4G_WAIT_REASON(3, addr, 4); // MH4 Genesis S2-17\n"
         "    SyncGpuThread();\n"),
    ],
    "src/video_core/renderer_vulkan/vk_swapchain.cpp": [
        ('#include "video_core/renderer_vulkan/vk_swapchain.h"\n',
         '#include "video_core/renderer_vulkan/vk_swapchain.h"\n'
         '#ifdef DEKOPON_PROFILING\n'
         '#include <cstdio>\n'
         '#include "video_core/gpu_thread.h"\n'
         '#endif\n'),
        ("    const bool use_vsync = Settings::values.use_vsync.GetValue();\n"
         "    const auto find_mode = [&modes](vk::PresentModeKHR requested) {\n",
         "    bool use_vsync = Settings::values.use_vsync.GetValue();\n"
         "#ifdef DEKOPON_PROFILING\n"
         "    // MH4 Genesis S2-19: --no-vsync (VideoCore::mh4g_no_vsync), and the mode the run got.\n"
         "    use_vsync = use_vsync && !VideoCore::mh4g_no_vsync.load(std::memory_order_relaxed);\n"
         "    struct PrintMode {\n"
         "        const vk::PresentModeKHR& mode;\n"
         "        const bool& vsync;\n"
         "        ~PrintMode() {\n"
         '            std::printf("mh4g: present mode %d (0 immediate, 1 mailbox, 2 fifo), vsync=%d\\n",\n'
         "                        static_cast<int>(mode), vsync ? 1 : 0);\n"
         "            std::fflush(stdout);\n"
         "        }\n"
         "    } print_mode{present_mode, use_vsync};\n"
         "#endif\n"
         "    const auto find_mode = [&modes](vk::PresentModeKHR requested) {\n"),
    ],
    "src/video_core/renderer_vulkan/vk_present_window.cpp": [
        ('#include "video_core/renderer_vulkan/vk_swapchain.h"\n',
         '#include "video_core/renderer_vulkan/vk_swapchain.h"\n'
         '#ifdef DEKOPON_PROFILING\n'
         '#include "video_core/gpu_thread.h"\n'
         '#endif\n'),
        ("    const bool use_vsync = Settings::values.use_vsync.GetValue();\n"
         "    const bool size_changed",
         "    bool use_vsync = Settings::values.use_vsync.GetValue();\n"
         "#ifdef DEKOPON_PROFILING\n"
         "    // MH4 Genesis S2-19: --no-vsync, see VideoCore::mh4g_no_vsync.\n"
         "    use_vsync = use_vsync && !VideoCore::mh4g_no_vsync.load(std::memory_order_relaxed);\n"
         "#endif\n"
         "    const bool size_changed"),
    ],
    "src/video_core/renderer_vulkan/vk_rasterizer.cpp": [
        ('MICROPROFILE_DEFINE(Vulkan_VertexCompact, "Vulkan", "Vertex compaction", MP_RGB(160, 60, 200));\n',
         'MICROPROFILE_DEFINE(Vulkan_VertexCompact, "Vulkan", "Vertex compaction", MP_RGB(160, 60, 200));\n'
         '// MH4 Genesis S2-15: the parts of Draw.\n'
         'MICROPROFILE_DEFINE(Vulkan_Framebuffer, "Vulkan", "Framebuffer surfaces", MP_RGB(200, 160, 60));\n'
         'MICROPROFILE_DEFINE(Vulkan_Textures, "Vulkan", "Texture units", MP_RGB(160, 200, 60));\n'
         'MICROPROFILE_DEFINE(Vulkan_Uniforms, "Vulkan", "LUTs and uniforms", MP_RGB(60, 200, 200));\n'
         'MICROPROFILE_DEFINE(Vulkan_BeginRendering, "Vulkan", "Begin rendering", MP_RGB(200, 60, 160));\n'),
        ("    const auto fb_helper = res_cache.GetFramebufferSurfaces(using_color_fb, using_depth_fb);\n",
         "    const auto fb_helper = [&] {\n"
         "        MICROPROFILE_SCOPE(Vulkan_Framebuffer);\n"
         "        return res_cache.GetFramebufferSurfaces(using_color_fb, using_depth_fb);\n"
         "    }();\n"),
        ("    SyncTextureUnits(framebuffer);\n"
         "    SyncUtilityTextures(framebuffer);\n",
         "    {\n"
         "        MICROPROFILE_SCOPE(Vulkan_Textures);\n"
         "        SyncTextureUnits(framebuffer);\n"
         "        SyncUtilityTextures(framebuffer);\n"
         "    }\n"),
        ("    SyncAndUploadLUTs();\n"
         "    SyncAndUploadLUTsLF();\n"
         "    UploadUniforms(accelerate);\n",
         "    {\n"
         "        MICROPROFILE_SCOPE(Vulkan_Uniforms);\n"
         "        SyncAndUploadLUTs();\n"
         "        SyncAndUploadLUTsLF();\n"
         "        UploadUniforms(accelerate);\n"
         "    }\n"),
        ("    renderpass_cache.BeginRendering(framebuffer, draw_rect);\n",
         "    {\n"
         "        MICROPROFILE_SCOPE(Vulkan_BeginRendering);\n"
         "        renderpass_cache.BeginRendering(framebuffer, draw_rect);\n"
         "    }\n"),
    ],
    "src/common/zone_profiler.cpp": [
        ("#include <algorithm>\n",
         "#include <algorithm>\n"
         "#include <cstdio>\n"),
        ('    return fmt::format("Zone profile over {:.1f} s, {} frames:{}", interval_ms / 1000.0, frames,\n'
         "                       report);\n",
         '    std::string result = fmt::format("Zone profile over {:.1f} s, {} frames:{}",\n'
         "                                     interval_ms / 1000.0, frames, report);\n"
         "#ifdef __SWITCH__\n"
         "    // MH4 Genesis S2-15: the log only reaches the SD card; nxlink -s shows stdout.\n"
         "    std::fputs(result.c_str(), stdout);\n"
         "    std::fputc('\\n', stdout);\n"
         "    std::fflush(stdout);\n"
         "#endif\n"
         "    return result;\n"),
    ],
}

out = []
for path, edits in EDITS.items():
    original = subprocess.run(["git", "-C", TREE, "show", f"HEAD:{path}"], check=True,
                              capture_output=True, text=True).stdout
    text = original
    for old, new in edits:
        count = text.count(old)
        if count != 1:
            sys.exit(f"{path}: anchor found {count} times:\n{old}")
        text = text.replace(old, new)
    out.extend(difflib.unified_diff(original.splitlines(keepends=True),
                                    text.splitlines(keepends=True),
                                    fromfile=f"a/{path}", tofile=f"b/{path}"))
with open(OUT, "w", newline="\n") as f:
    f.writelines(out)
print(f"wrote {OUT}: {sum(1 for _ in out)} lines")
