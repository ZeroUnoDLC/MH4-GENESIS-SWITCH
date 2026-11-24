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
- S2-18's --flush-no-wait ceiling experiment was replaced by step 3 of patches/0006 (ADR-002),
  which only skips reads of memory the GPU never wrote, and left this patch.
- S2-19, experiment only: with VideoCore::mh4g_no_vsync set (mh4g_runtime's --no-vsync), the
  Vulkan swapchain picks its present mode as if VSync were off, without touching the user's
  setting (Dekopon reads it every frame and saves it when a menu closes). Every present mode
  chosen is printed as `mh4g: present mode`.
- S2-20: the Vulkan scheduler's worker thread brackets each command buffer with GPU timestamps
  and prints, every 10 s, an `mh4g-gpu` line with the submissions, the milliseconds the GPU ran
  them, the gaps between them and the longest one. A Scheduler::Wait that blocks on the real GPU
  joins the wait report as kind `vk-wait` (VideoCore::WaitScope). S3-06 (E51): on Switch the
  timestamps are read at 614.4 MHz, not at the 1 ns per tick NXVK reports.
- S3-10: RenderManager brackets each render pass with two more timestamps (GpuPassBegin,
  GpuPassEnd), and every 10 s an `mh4g-gpu-rt` line gives the GPU time of the render areas that
  took the most, by size (shadow passes apart), to see where a frame's GPU time goes at 3x.
- S2-21's --dup-flush experiment became step 1 of patches/0006 (ADR-002) and left this patch.

0005 applies on top of 0006 (tools/dekopon_gpu_sync.py): each file is diffed from its 0006 state.

The patch touches none of the files of 0001, so tools/g06_hybrid.sh can reset its files to the
pinned commit and apply a new version over an old one.

usage: dekopon_zones.py <dekopon tree> <output patch>
"""
import difflib
import sys

import dekopon_gpu_sync  # tools/, next to this script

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

constexpr std::size_t WaitDepth = VideoCore::WaitScope::Depth;
constexpr std::size_t WaitSlots = 64;
constexpr std::size_t WaitPrinted = 12;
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
    static constexpr const char* Kinds[] = {"other", "flush", "flush+invalidate", "reg-read",
                                            "vk-wait"};
    std::printf("mh4g-waits over %.1f s: %llu waits, %.2f ms, %zu stacks, %llu dropped\n",
                std::chrono::duration<double>(now - g_wait_since).count(),
                static_cast<unsigned long long>(waits), ms, g_wait_used,
                static_cast<unsigned long long>(g_wait_dropped));
    for (std::size_t i = 0; i < std::min(g_wait_used, WaitPrinted); ++i) {
        const WaitStack& stack = g_wait_stacks[i];
        std::printf("mh4g-wait %zu: %llu waits %.2f ms %s", i + 1,
                    static_cast<unsigned long long>(stack.count), stack.ms,
                    Kinds[stack.kind < 5 ? stack.kind : 0]);
        if (stack.kind >= 1 && stack.kind <= 3) {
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
                double ms, const WaitReasonState& reason) {
    const auto now = std::chrono::steady_clock::now();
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
        if (reason.kind >= 1 && reason.kind <= 3) {
            slot->addr_min = std::min(slot->addr_min, reason.addr);
            slot->addr_end = std::max(slot->addr_end, reason.addr + reason.size);
        }
    }
    if (now - g_wait_since >= WaitInterval) {
        PrintWaits(now);
    }
}

std::int64_t NowNs() {
    return std::chrono::duration_cast<std::chrono::nanoseconds>(
               std::chrono::steady_clock::now().time_since_epoch())
        .count();
}

} // namespace
#endif
'''

WAIT_SCOPE_IMPL = '''#ifdef DEKOPON_PROFILING
void NoteWaitReason(u32 kind, u32 addr, u32 size) {
    t_wait_reason = {kind, addr, size};
}

WaitScope::WaitScope(u32 kind_) : kind{kind_} {
    FrameCollector collector{&frames, 0};
    _Unwind_Backtrace(CollectFrame, &collector);
    depth = collector.depth;
    start_ns = NowNs();
}

WaitScope::~WaitScope() {
    const WaitReasonState reason = kind == 0 ? t_wait_reason : WaitReasonState{kind, 0, 0};
    RecordWait(frames, depth, static_cast<double>(NowNs() - start_ns) / 1e6, reason);
}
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

// MH4 Genesis S2-17, S2-20: records the enclosing wait that blocks, with the caller's host stack,
// for the mh4g-wait report. kind 0 takes the reason noted with NoteWaitReason (a wait on the async
// GPU thread); kind 4 is a Vulkan Scheduler::Wait that blocks on the real GPU.
class WaitScope {
public:
    static constexpr std::size_t Depth = 24;

    explicit WaitScope(u32 kind);
    ~WaitScope();
    WaitScope(const WaitScope&) = delete;
    WaitScope& operator=(const WaitScope&) = delete;

private:
    std::array<std::uintptr_t, Depth> frames{};
    std::size_t depth{};
    std::int64_t start_ns{};
    u32 kind;
};

// MH4 Genesis S2-19, experiment only (mh4g_runtime's --no-vsync): the Vulkan swapchain behaves as
// if VSync were off (immediate or mailbox present mode), without touching the user's setting.
inline std::atomic_bool mh4g_no_vsync{false};
#else
#define MH4G_WAIT_REASON(kind, addr, size) static_cast<void>(0)
#endif

} // namespace VideoCore
'''

GPU_TIMESTAMPS = r'''
#ifdef DEKOPON_PROFILING
// MH4 Genesis S2-20: how long the real GPU runs each submission. The worker thread writes a
// timestamp when it begins a command buffer and another just before submitting it, and reads both
// once the submission's tick is done. Every 10 s the totals go to stdout as an mh4g-gpu line.
// There is one Scheduler per renderer, and only the worker thread touches this after the
// constructor, so the state is file-local and unlocked.
namespace {

constexpr u32 GpuQueryPairs = 64;
constexpr auto GpuInterval = std::chrono::seconds(10);

struct GpuSubmission {
    u32 pair;
    u64 tick;
};

struct GpuTimestamps {
    vk::Device device{};
    vk::QueryPool pool{};
    double ns_per_tick = 0.0;
    u64 valid_mask = 0;
    u32 next_pair = 0;
    u32 open_pair = UINT32_MAX;
    std::array<GpuSubmission, GpuQueryPairs> pending{};
    u32 pending_head = 0;
    u32 pending_count = 0;
    u64 last_end = 0;
    u64 submits = 0;
    double busy_ms = 0.0;
    double gap_ms = 0.0;
    double longest_ms = 0.0;
    std::chrono::steady_clock::time_point since{};
};

GpuTimestamps g_gpu;

// MH4 Genesis S3-10: GPU time of each render pass, by the size of its render area (shadow passes
// apart). A pass gets two bottom-of-pipe timestamps, at its start and after its end, so it counts
// from the end of the work before it to the end of its own, and the passes add up without
// overlapping. It gets its submission's tick at GpuEnd and is read once that tick is done.
constexpr u32 GpuPassPairs = 1024;

struct GpuPass {
    u32 pair;
    u32 key;  // width | height << 15 | shadow << 31
    u64 tick; // 0 until its submission is known
};

struct GpuPasses {
    vk::QueryPool pool{};
    u32 next_pair = 0;
    std::array<GpuPass, GpuPassPairs> ring{};
    u32 head = 0;
    u32 count = 0;      // passes waiting to be read, in submission order
    u32 unassigned = 0; // the last ones of them, in the command buffer being recorded
    bool open = false;  // a pass began and has not ended
    std::unordered_map<u32, std::pair<double, u64>> totals; // key -> ms, passes
    u64 skipped = 0;
};

GpuPasses g_passes;

void GpuInit(const Instance& instance) {
    const auto families = instance.GetPhysicalDevice().getQueueFamilyProperties();
    const u32 family = instance.GetGraphicsQueueFamilyIndex();
    const u32 bits = family < families.size() ? families[family].timestampValidBits : 0;
    if (bits == 0) {
        std::printf("mh4g-gpu: the graphics queue has no timestamps\n");
        return;
    }
    g_gpu.valid_mask = bits >= 64 ? ~u64(0) : (u64(1) << bits) - 1;
    g_gpu.ns_per_tick = instance.GetPhysicalDevice().getProperties().limits.timestampPeriod;
#ifdef __SWITCH__
    // MH4 Genesis S3-06 (E51): NXVK reports 1 ns per tick, but the Tegra X1's GPU timestamps count
    // at 614.4 MHz: busy time plus gaps covered 6.15 s of every 10 s of wall time, at any load.
    g_gpu.ns_per_tick = 1e9 / 614'400'000.0;
#endif
    g_gpu.device = instance.GetDevice();
    try {
        g_gpu.pool = g_gpu.device.createQueryPool(vk::QueryPoolCreateInfo{
            .queryType = vk::QueryType::eTimestamp,
            .queryCount = GpuQueryPairs * 2,
        });
    } catch (const vk::SystemError& err) {
        std::printf("mh4g-gpu: no timestamp pool (%s)\n", err.what());
        return;
    }
    try {
        g_passes.pool = g_gpu.device.createQueryPool(vk::QueryPoolCreateInfo{
            .queryType = vk::QueryType::eTimestamp,
            .queryCount = GpuPassPairs * 2,
        });
    } catch (const vk::SystemError& err) {
        std::printf("mh4g-gpu: no render pass timestamp pool (%s)\n", err.what());
    }
    std::printf("mh4g-gpu: timestamps on, %u valid bits, %.3f ns per tick\n", bits,
                g_gpu.ns_per_tick);
    std::fflush(stdout);
}

void GpuBegin(vk::CommandBuffer cmdbuf) {
    if (!g_gpu.pool || g_gpu.pending_count + 1 >= GpuQueryPairs) {
        g_gpu.open_pair = UINT32_MAX;
        return;
    }
    const u32 pair = g_gpu.next_pair;
    g_gpu.next_pair = (pair + 1) % GpuQueryPairs;
    cmdbuf.resetQueryPool(g_gpu.pool, pair * 2, 2);
    cmdbuf.writeTimestamp(vk::PipelineStageFlagBits::eTopOfPipe, g_gpu.pool, pair * 2);
    g_gpu.open_pair = pair;
}

void GpuEnd(vk::CommandBuffer cmdbuf, u64 tick) {
    // S3-10: the passes recorded into this command buffer go with its tick.
    for (u32 i = 0; i < g_passes.unassigned; ++i) {
        g_passes.ring[(g_passes.head + g_passes.count - 1 - i) % GpuPassPairs].tick = tick;
    }
    g_passes.unassigned = 0;
    if (g_gpu.open_pair == UINT32_MAX) {
        return;
    }
    cmdbuf.writeTimestamp(vk::PipelineStageFlagBits::eBottomOfPipe, g_gpu.pool,
                          g_gpu.open_pair * 2 + 1);
    g_gpu.pending[(g_gpu.pending_head + g_gpu.pending_count) % GpuQueryPairs] = {g_gpu.open_pair,
                                                                                  tick};
    ++g_gpu.pending_count;
    g_gpu.open_pair = UINT32_MAX;
}

void GpuCollect(const MasterSemaphore& semaphore) {
    if (!g_gpu.pool) {
        return;
    }
    while (g_gpu.pending_count > 0 && semaphore.IsFree(g_gpu.pending[g_gpu.pending_head].tick)) {
        const u32 pair = g_gpu.pending[g_gpu.pending_head].pair;
        std::array<u64, 2> stamps{};
        const vk::Result result = g_gpu.device.getQueryPoolResults(
            g_gpu.pool, pair * 2, 2, sizeof(stamps), stamps.data(), sizeof(u64),
            vk::QueryResultFlagBits::e64);
        if (result != vk::Result::eSuccess) {
            break;
        }
        g_gpu.pending_head = (g_gpu.pending_head + 1) % GpuQueryPairs;
        --g_gpu.pending_count;
        const u64 begin = stamps[0] & g_gpu.valid_mask;
        const u64 end = stamps[1] & g_gpu.valid_mask;
        if (end >= begin) {
            const double ms = static_cast<double>(end - begin) * g_gpu.ns_per_tick / 1e6;
            g_gpu.busy_ms += ms;
            g_gpu.longest_ms = std::max(g_gpu.longest_ms, ms);
            if (g_gpu.last_end != 0 && begin >= g_gpu.last_end) {
                g_gpu.gap_ms +=
                    static_cast<double>(begin - g_gpu.last_end) * g_gpu.ns_per_tick / 1e6;
            }
            g_gpu.last_end = end;
            ++g_gpu.submits;
        }
    }
    // S3-10: the render passes of the submissions that are done.
    while (g_passes.count > 0 && g_passes.ring[g_passes.head].tick != 0 &&
           semaphore.IsFree(g_passes.ring[g_passes.head].tick)) {
        const GpuPass& pass = g_passes.ring[g_passes.head];
        std::array<u64, 2> stamps{};
        const vk::Result result = g_gpu.device.getQueryPoolResults(
            g_passes.pool, pass.pair * 2, 2, sizeof(stamps), stamps.data(), sizeof(u64),
            vk::QueryResultFlagBits::e64);
        // Its submission is done, so a timestamp still missing was never written: drop the pass.
        const u64 begin = stamps[0] & g_gpu.valid_mask;
        const u64 end = stamps[1] & g_gpu.valid_mask;
        if (result != vk::Result::eSuccess) {
            ++g_passes.skipped;
        } else if (end >= begin) {
            auto& total = g_passes.totals[pass.key];
            total.first += static_cast<double>(end - begin) * g_gpu.ns_per_tick / 1e6;
            ++total.second;
        }
        g_passes.head = (g_passes.head + 1) % GpuPassPairs;
        --g_passes.count;
    }
    const auto now = std::chrono::steady_clock::now();
    if (g_gpu.since == std::chrono::steady_clock::time_point{}) {
        g_gpu.since = now;
    } else if (now - g_gpu.since >= GpuInterval) {
        const double seconds = std::chrono::duration<double>(now - g_gpu.since).count();
        // ADR-002's set of GPU-written memory, which only grows (revision condition 2).
        const VideoCore::GpuWrittenStats written = VideoCore::GetGpuWrittenStats();
        std::printf("mh4g-gpu over %.1f s: %llu submits, busy %.2f ms (%.2f ms/s), gaps %.2f ms, "
                    "longest %.2f ms; gpu-written %zu intervals, %.1f KiB\n",
                    seconds, static_cast<unsigned long long>(g_gpu.submits), g_gpu.busy_ms,
                    g_gpu.busy_ms / seconds, g_gpu.gap_ms, g_gpu.longest_ms, written.intervals,
                    static_cast<double>(written.bytes) / 1024.0);
        // S3-10: the render areas that took the most GPU time, as WxH:ms/passes (s: shadow).
        std::vector<std::pair<u32, std::pair<double, u64>>> areas(g_passes.totals.begin(),
                                                                  g_passes.totals.end());
        std::sort(areas.begin(), areas.end(),
                  [](const auto& a, const auto& b) { return a.second.first > b.second.first; });
        double passes_ms = 0.0;
        for (const auto& area : areas) {
            passes_ms += area.second.first;
        }
        std::printf("mh4g-gpu-rt over %.1f s: passes %.2f ms, skipped %llu;", seconds, passes_ms,
                    static_cast<unsigned long long>(g_passes.skipped));
        for (std::size_t i = 0; i < areas.size() && i < 12; ++i) {
            const u32 key = areas[i].first;
            std::printf(" %ux%u%s:%.1f/%llu", key & 0x7FFF, (key >> 15) & 0xFFFF,
                        (key >> 31) ? "s" : "", areas[i].second.first,
                        static_cast<unsigned long long>(areas[i].second.second));
        }
        std::printf("\n");
        g_passes.totals.clear();
        g_passes.skipped = 0;
        std::fflush(stdout);
        g_gpu.submits = 0;
        g_gpu.busy_ms = 0.0;
        g_gpu.gap_ms = 0.0;
        g_gpu.longest_ms = 0.0;
        g_gpu.since = now;
    }
}

} // namespace

// S3-10: see GpuPasses. The worker thread calls both while it records a command buffer.
void GpuPassBegin(vk::CommandBuffer cmdbuf, u32 width, u32 height, bool shadow) {
    g_passes.open = false;
    if (!g_passes.pool || g_passes.count + 1 >= GpuPassPairs) {
        ++g_passes.skipped;
        return;
    }
    const u32 pair = g_passes.next_pair;
    g_passes.next_pair = (pair + 1) % GpuPassPairs;
    cmdbuf.resetQueryPool(g_passes.pool, pair * 2, 2);
    cmdbuf.writeTimestamp(vk::PipelineStageFlagBits::eBottomOfPipe, g_passes.pool, pair * 2);
    const u32 key = (width & 0x7FFF) | ((height & 0xFFFF) << 15) | (shadow ? 1u << 31 : 0u);
    g_passes.ring[(g_passes.head + g_passes.count) % GpuPassPairs] = {pair, key, 0};
    ++g_passes.count;
    ++g_passes.unassigned;
    g_passes.open = true;
}

void GpuPassEnd(vk::CommandBuffer cmdbuf) {
    if (!g_passes.open) {
        return;
    }
    const u32 pair = g_passes.ring[(g_passes.head + g_passes.count - 1) % GpuPassPairs].pair;
    cmdbuf.writeTimestamp(vk::PipelineStageFlagBits::eBottomOfPipe, g_passes.pool, pair * 2 + 1);
    g_passes.open = false;
}
#endif
'''

EDITS = {
    "src/video_core/renderer_vulkan/vk_scheduler.cpp": [
        ('#include "video_core/renderer_vulkan/vk_scheduler.h"\n',
         '#include "video_core/renderer_vulkan/vk_scheduler.h"\n'
         '#ifdef DEKOPON_PROFILING\n'
         '#include <algorithm>\n'
         '#include <array>\n'
         '#include <chrono>\n'
         '#include <cstdint>\n'
         '#include <cstdio>\n'
         '#include <optional>\n'
         '#include <unordered_map>\n'
         '#include <utility>\n'
         '#include <vector>\n'
         '#include "video_core/gpu_thread.h"\n'
         '#endif\n'),
        ('MICROPROFILE_DEFINE(Vulkan_Submit, "Vulkan", "Submit Exectution", MP_RGB(255, 192, 255));\n',
         'MICROPROFILE_DEFINE(Vulkan_Submit, "Vulkan", "Submit Exectution", MP_RGB(255, 192, 255));\n'
         '// MH4 Genesis S2-15: time the CPU spends waiting for the GPU to finish a submission.\n'
         'MICROPROFILE_DEFINE(Vulkan_WaitGPU, "Vulkan", "Wait for GPU", MP_RGB(255, 128, 128));\n'),
        ("namespace Vulkan {\n\nnamespace {\n",
         "namespace Vulkan {\n" + GPU_TIMESTAMPS + "\nnamespace {\n"),
        ("      command_pool{instance, master_semaphore.get()}, use_worker_thread{true} {\n"
         "    AllocateWorkerCommandBuffers();\n",
         "      command_pool{instance, master_semaphore.get()}, use_worker_thread{true} {\n"
         "#ifdef DEKOPON_PROFILING\n"
         "    GpuInit(instance); // MH4 Genesis S2-20\n"
         "#endif\n"
         "    AllocateWorkerCommandBuffers();\n"),
        ("void Scheduler::Wait(u64 tick) {\n",
         "void Scheduler::Wait(u64 tick) {\n"
         "    MICROPROFILE_SCOPE(Vulkan_WaitGPU);\n"
         "#ifdef DEKOPON_PROFILING\n"
         "    // MH4 Genesis S2-20: who blocks on the real GPU.\n"
         "    std::optional<VideoCore::WaitScope> wait_scope;\n"
         "    if (!master_semaphore->IsFree(tick)) {\n"
         "        wait_scope.emplace(4);\n"
         "    }\n"
         "#endif\n"),
        ("    current_cmdbuf = command_pool.Commit();\n"
         "    current_cmdbuf.begin(begin_info);\n",
         "    current_cmdbuf = command_pool.Commit();\n"
         "    current_cmdbuf.begin(begin_info);\n"
         "#ifdef DEKOPON_PROFILING\n"
         "    GpuBegin(current_cmdbuf); // MH4 Genesis S2-20\n"
         "#endif\n"),
        ("        std::scoped_lock lock{submit_mutex};\n"
         "        master_semaphore->SubmitWork(cmdbuf, wait_semaphore, signal_semaphore, signal_value);\n",
         "        std::scoped_lock lock{submit_mutex};\n"
         "#ifdef DEKOPON_PROFILING\n"
         "        GpuEnd(cmdbuf, signal_value); // MH4 Genesis S2-20\n"
         "#endif\n"
         "        master_semaphore->SubmitWork(cmdbuf, wait_semaphore, signal_semaphore, signal_value);\n"
         "#ifdef DEKOPON_PROFILING\n"
         "        GpuCollect(*master_semaphore);\n"
         "#endif\n"),
    ],
    "src/video_core/renderer_vulkan/vk_scheduler.h": [
        ("namespace Vulkan {\n",
         "namespace Vulkan {\n"
         "\n"
         "#ifdef DEKOPON_PROFILING\n"
         "// MH4 Genesis S3-10: GPU time of each render pass, by the size of its render area (shadow\n"
         "// passes apart), reported every 10 s as mh4g-gpu-rt. The worker thread calls both while it\n"
         "// records a command buffer (RenderManager's BeginRendering and EndRendering).\n"
         "void GpuPassBegin(vk::CommandBuffer cmdbuf, u32 width, u32 height, bool shadow);\n"
         "void GpuPassEnd(vk::CommandBuffer cmdbuf);\n"
         "#endif\n"),
    ],
    "src/video_core/renderer_vulkan/vk_render_manager.cpp": [
        ("    scheduler.Record([info = new_pass](vk::CommandBuffer cmdbuf) {\n",
         "    scheduler.Record([info = new_pass, mh4g_shadow = shadow_rendering](vk::CommandBuffer cmdbuf) {\n"),
        ("        cmdbuf.beginRenderPass(renderpass_begin_info, vk::SubpassContents::eInline);\n",
         "#ifdef DEKOPON_PROFILING\n"
         "        GpuPassBegin(cmdbuf, info.render_area.extent.width, info.render_area.extent.height,\n"
         "                     mh4g_shadow); // MH4 Genesis S3-10\n"
         "#endif\n"
         "        cmdbuf.beginRenderPass(renderpass_begin_info, vk::SubpassContents::eInline);\n"),
        ("        cmdbuf.endRenderPass();\n"
         "        if (num_barriers == 0) {\n",
         "        cmdbuf.endRenderPass();\n"
         "#ifdef DEKOPON_PROFILING\n"
         "        GpuPassEnd(cmdbuf); // MH4 Genesis S3-10\n"
         "#endif\n"
         "        if (num_barriers == 0) {\n"),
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
         WAIT_SCOPE_IMPL + "void GPUThread::WaitIdle() {\n"),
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
         "    const WaitScope wait_scope{0};\n"
         "#endif\n"),
    ],
    "src/video_core/gpu.cpp": [
        ("void GPU::FlushRegion(PAddr addr, u32 size) {\n",
         "void GPU::FlushRegion(PAddr addr, u32 size) {\n"
         "    MH4G_WAIT_REASON(1, addr, size); // MH4 Genesis S2-17\n"),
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
    # The file as patches/0006 leaves it: 0005 applies on top.
    original = dekopon_gpu_sync.apply(path, dekopon_gpu_sync.pinned(TREE, path))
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
