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
- S4-02: in a burst of ~1500 consecutive draws every 10 s, a timestamp after each draw (and at
  each render pass start) gives each draw's GPU time; `mh4g-gpu-draw` lines total them by vertex
  count, geometry shader, fragment and vertex shader id and viewport size.
- S4-02: with VK_KHR_pipeline_executable_properties, every graphics pipeline keeps NAK's statistics
  of its stages, noted by shader id (NoteShaderStats). The draw report also totals the draws by
  geometry shader id, and each vertex, fragment or geometry shader it lists gets one `mh4g-shader`
  line per id with its instructions, static cycles, GPRs, warps per SM, spills and fills.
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

// MH4 Genesis S4-02: the GPU time of each draw in a burst of up to GpuDrawBurst consecutive draws
// every 10 s. One bottom-of-pipe timestamp after each draw, and one at each render pass start in
// the burst: a draw counts from the stamp before it, so the draws add up without overlapping, and
// what happens between passes goes to the pass start, which is not counted. A query pool cannot be
// reset inside a render pass, so the whole pool is reset when a burst starts, at the beginning of
// a command buffer, and the burst uses its queries in order.
constexpr u32 GpuDrawQueries = 2048;
constexpr u32 GpuDrawBurst = 1500;
constexpr auto GpuDrawEvery = std::chrono::seconds(10);

struct GpuDrawEntry {
    u64 tick; // 0 until its submission is known
    bool pass_start;
    GpuDrawKey key;
};

struct GpuDrawTotal {
    double ms = 0.0;
    u64 draws = 0;
    u64 vertices = 0;
    void Add(double add_ms, u32 add_vertices) {
        ms += add_ms;
        ++draws;
        vertices += add_vertices;
    }
};

struct GpuDraws {
    vk::QueryPool pool{};
    std::array<GpuDrawEntry, GpuDrawQueries> entries{};
    u32 recorded = 0;   // entries of the current burst; entry i uses query i
    u32 read = 0;       // of them, read back
    u32 unassigned = 0; // the last recorded ones, in the command buffer being recorded
    u32 draws = 0;      // draws in the current burst
    bool sampling = false;
    std::chrono::steady_clock::time_point next{};
    u64 last_stamp = 0;
    bool have_last = false;
    // Totals since the last report.
    u64 bursts = 0;
    std::array<GpuDrawTotal, 6> by_vertices{}; // 0-15, 16-63, 64-255, 256-1023, 1024-4095, more
    GpuDrawTotal all, gs_on, gs_off, software;
    std::unordered_map<u64, GpuDrawTotal> by_fs, by_vs, by_gs;
    std::unordered_map<u32, GpuDrawTotal> by_viewport;
    // S5-01 step 2: fragment shader and viewport together, to tell which screen each pass draws.
    std::unordered_map<u64, std::unordered_map<u32, GpuDrawTotal>> by_fs_vp;
};

GpuDraws g_draws;

void GpuDrawStamp(vk::CommandBuffer cmdbuf, bool pass_start, const GpuDrawKey& key) {
    if (!g_draws.sampling) {
        return;
    }
    if (g_draws.recorded >= GpuDrawQueries || g_draws.draws >= GpuDrawBurst) {
        g_draws.sampling = false; // the burst is full
        return;
    }
    const u32 query = g_draws.recorded;
    cmdbuf.writeTimestamp(vk::PipelineStageFlagBits::eBottomOfPipe, g_draws.pool, query);
    g_draws.entries[query] = {0, pass_start, key};
    ++g_draws.recorded;
    ++g_draws.unassigned;
    if (!pass_start) {
        ++g_draws.draws;
    }
}

// MH4 Genesis S4-02: NAK's statistics of each shader (VK_KHR_pipeline_executable_properties), by
// stage (0 vertex, 1 fragment, 2 geometry: the order of PipelineInfo's shader ids) and id, from the
// first pipeline built with it. Pipeline workers note them (NoteShaderStats); the worker thread
// prints each one once, when the draw report lists its shader.
struct ShaderStats {
    u64 instructions = 0;
    u64 cycles = 0;
    u64 gprs = 0;
    u64 warps = 0;
    u64 spills = 0;
    u64 fills = 0;
    u64 code = 0;
};

std::mutex g_stats_mutex;
std::array<std::unordered_map<u64, ShaderStats>, 3> g_shader_stats;
std::array<std::unordered_set<u64>, 3> g_stats_printed; // the worker thread's
// MH4 Genesis S4-06: what each fragment shader does (NoteFragmentFeatures), printed as mh4g-fs after
// its statistics.
std::unordered_map<u64, std::string> g_fs_features;

void PrintShaderStats(int stage, u64 id) {
    if (stage < 0 || stage > 2 || id == 0 || g_stats_printed[stage].contains(id)) {
        return;
    }
    ShaderStats s;
    {
        std::scoped_lock lock{g_stats_mutex};
        const auto it = g_shader_stats[stage].find(id);
        if (it == g_shader_stats[stage].end()) {
            return; // no pipeline with statistics yet: at the next report
        }
        s = it->second;
    }
    g_stats_printed[stage].insert(id);
    static constexpr const char* names[] = {"vs", "fs", "gs"};
    using ull = unsigned long long;
    std::printf("mh4g-shader %s %llx: instructions=%llu cycles=%llu gprs=%llu warps=%llu "
                "spills=%llu fills=%llu code=%llu\n",
                names[stage], static_cast<ull>(id), static_cast<ull>(s.instructions),
                static_cast<ull>(s.cycles), static_cast<ull>(s.gprs), static_cast<ull>(s.warps),
                static_cast<ull>(s.spills), static_cast<ull>(s.fills), static_cast<ull>(s.code));
    if (stage == 1) {
        std::string features;
        {
            std::scoped_lock lock{g_stats_mutex};
            const auto it = g_fs_features.find(id);
            if (it != g_fs_features.end()) {
                features = it->second;
            }
        }
        if (!features.empty()) {
            std::printf("mh4g-fs %llx: %s\n", static_cast<ull>(id), features.c_str());
        }
    }
}

// stage: the shader stage of the map's keys, whose statistics follow the line (-1: none).
template <class Map>
void PrintTopDraws(const char* label, const Map& map, std::size_t count, int stage) {
    std::vector<std::pair<typename Map::key_type, GpuDrawTotal>> top(map.begin(), map.end());
    std::sort(top.begin(), top.end(),
              [](const auto& a, const auto& b) { return a.second.ms > b.second.ms; });
    std::printf("mh4g-gpu-draw %s (%zu):", label, top.size());
    for (std::size_t i = 0; i < top.size() && i < count; ++i) {
        std::printf(" %llx:%.2f/%llu/%llu", static_cast<unsigned long long>(top[i].first),
                    top[i].second.ms, static_cast<unsigned long long>(top[i].second.draws),
                    static_cast<unsigned long long>(top[i].second.vertices));
    }
    std::printf("\n");
    for (std::size_t i = 0; stage >= 0 && i < top.size() && i < count; ++i) {
        PrintShaderStats(stage, static_cast<u64>(top[i].first));
    }
}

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
    try {
        g_draws.pool = g_gpu.device.createQueryPool(vk::QueryPoolCreateInfo{
            .queryType = vk::QueryType::eTimestamp,
            .queryCount = GpuDrawQueries,
        });
    } catch (const vk::SystemError& err) {
        std::printf("mh4g-gpu: no draw timestamp pool (%s)\n", err.what());
    }
    std::printf("mh4g-gpu: timestamps on, %u valid bits, %.3f ns per tick\n", bits,
                g_gpu.ns_per_tick);
    std::fflush(stdout);
}

void GpuBegin(vk::CommandBuffer cmdbuf) {
    // S4-02: a new burst of draw timestamps, once the last one was read and its time has come.
    if (g_draws.pool && !g_draws.sampling && g_draws.read == g_draws.recorded) {
        const auto now = std::chrono::steady_clock::now();
        if (now >= g_draws.next) {
            cmdbuf.resetQueryPool(g_draws.pool, 0, GpuDrawQueries);
            g_draws.recorded = g_draws.read = g_draws.unassigned = g_draws.draws = 0;
            g_draws.have_last = false;
            g_draws.sampling = true;
            g_draws.next = now + GpuDrawEvery;
            ++g_draws.bursts;
        }
    }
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
    // S4-02: and so do its draw timestamps.
    for (u32 i = 0; i < g_draws.unassigned; ++i) {
        g_draws.entries[g_draws.recorded - 1 - i].tick = tick;
    }
    g_draws.unassigned = 0;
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
    // S4-02: the burst's draws whose submissions are done, in order.
    while (g_draws.read < g_draws.recorded && g_draws.entries[g_draws.read].tick != 0 &&
           semaphore.IsFree(g_draws.entries[g_draws.read].tick)) {
        const GpuDrawEntry& entry = g_draws.entries[g_draws.read];
        u64 stamp = 0;
        const vk::Result result = g_gpu.device.getQueryPoolResults(
            g_draws.pool, g_draws.read, 1, sizeof(stamp), &stamp, sizeof(u64),
            vk::QueryResultFlagBits::e64);
        ++g_draws.read;
        if (result != vk::Result::eSuccess) {
            g_draws.have_last = false;
            continue;
        }
        stamp &= g_gpu.valid_mask;
        if (!entry.pass_start && g_draws.have_last && stamp >= g_draws.last_stamp) {
            const double ms =
                static_cast<double>(stamp - g_draws.last_stamp) * g_gpu.ns_per_tick / 1e6;
            const GpuDrawKey& key = entry.key;
            const u32 v = key.vertices;
            const std::size_t bucket = v < 16 ? 0 : v < 64 ? 1 : v < 256 ? 2 : v < 1024 ? 3
                                     : v < 4096 ? 4 : 5;
            g_draws.all.Add(ms, v);
            g_draws.by_vertices[bucket].Add(ms, v);
            (key.gs ? g_draws.gs_on : g_draws.gs_off).Add(ms, v);
            if (!key.accelerated) {
                g_draws.software.Add(ms, v);
            }
            g_draws.by_fs[key.fs].Add(ms, v);
            g_draws.by_vs[key.vs].Add(ms, v);
            if (key.gs_id != 0) {
                g_draws.by_gs[key.gs_id].Add(ms, v);
            }
            g_draws.by_viewport[(u32{key.viewport_w} << 16) | key.viewport_h].Add(ms, v);
            g_draws.by_fs_vp[key.fs][(u32{key.viewport_w} << 16) | key.viewport_h].Add(ms, v);
        }
        g_draws.last_stamp = stamp;
        g_draws.have_last = true;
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
        // S4-02: the draws read since the last report, as ms/draws/vertices.
        if (g_draws.all.draws > 0) {
            const auto total = [](const char* name, const GpuDrawTotal& t) {
                std::printf(" %s:%.2f/%llu/%llu", name, t.ms, static_cast<unsigned long long>(t.draws),
                            static_cast<unsigned long long>(t.vertices));
            };
            std::printf("mh4g-gpu-draw bursts %llu: %.1f us a draw;",
                        static_cast<unsigned long long>(g_draws.bursts),
                        g_draws.all.ms * 1000.0 / static_cast<double>(g_draws.all.draws));
            total("all", g_draws.all);
            static constexpr const char* bucket_names[] = {"v0-15",     "v16-63",     "v64-255",
                                                           "v256-1023", "v1024-4095", "v4096+"};
            for (std::size_t i = 0; i < g_draws.by_vertices.size(); ++i) {
                total(bucket_names[i], g_draws.by_vertices[i]);
            }
            total("gs", g_draws.gs_on);
            total("nogs", g_draws.gs_off);
            total("sw", g_draws.software);
            std::printf("\n");
            PrintTopDraws("fs", g_draws.by_fs, 8, 1);
            PrintTopDraws("vs", g_draws.by_vs, 6, 0);
            PrintTopDraws("gsid", g_draws.by_gs, 4, 2);
            PrintTopDraws("vp", g_draws.by_viewport, 6, -1);
            // S5-01 step 2: the 16 costliest fragment shader and viewport pairs, as
            // fs@WxH:ms/draws/vertices (the viewport in scaled pixels).
            struct FsVp {
                u64 fs;
                u32 vp;
                GpuDrawTotal total;
            };
            std::vector<FsVp> pairs;
            for (const auto& [fs, vps] : g_draws.by_fs_vp) {
                for (const auto& [vp, total] : vps) {
                    pairs.push_back({fs, vp, total});
                }
            }
            std::sort(pairs.begin(), pairs.end(),
                      [](const FsVp& a, const FsVp& b) { return a.total.ms > b.total.ms; });
            std::printf("mh4g-gpu-draw fsvp (%zu):", pairs.size());
            for (std::size_t i = 0; i < pairs.size() && i < 16; ++i) {
                std::printf(" %llx@%ux%u:%.2f/%llu/%llu",
                            static_cast<unsigned long long>(pairs[i].fs), pairs[i].vp >> 16,
                            pairs[i].vp & 0xFFFF, pairs[i].total.ms,
                            static_cast<unsigned long long>(pairs[i].total.draws),
                            static_cast<unsigned long long>(pairs[i].total.vertices));
            }
            std::printf("\n");
        }
        g_draws.bursts = 0;
        g_draws.by_vertices = {};
        g_draws.all = g_draws.gs_on = g_draws.gs_off = g_draws.software = GpuDrawTotal{};
        g_draws.by_fs.clear();
        g_draws.by_vs.clear();
        g_draws.by_gs.clear();
        g_draws.by_viewport.clear();
        g_draws.by_fs_vp.clear();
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
    GpuDrawStamp(cmdbuf, true, GpuDrawKey{}); // S4-02: where the pass's first draw counts from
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

// S4-02: see GpuDraws. The worker thread calls it right after recording a draw.
void GpuDrawMark(vk::CommandBuffer cmdbuf, const GpuDrawKey& key) {
    GpuDrawStamp(cmdbuf, false, key);
}

// S4-06: see g_fs_features. ShaderDiskCache::UseFragmentShader calls it once per shader.
void NoteFragmentFeatures(u64 id, std::string features) {
    std::scoped_lock lock{g_stats_mutex};
    g_fs_features.try_emplace(id, std::move(features));
}

// S4-02: see ShaderStats. A pipeline worker calls it after building a pipeline.
void NoteShaderStats(vk::Device device, vk::Pipeline pipeline, const u64* ids) {
    try {
        const auto executables =
            device.getPipelineExecutablePropertiesKHR(vk::PipelineInfoKHR{.pipeline = pipeline});
        for (u32 i = 0; i < executables.size(); ++i) {
            const vk::ShaderStageFlags stages = executables[i].stages;
            const int stage = (stages & vk::ShaderStageFlagBits::eVertex)     ? 0
                              : (stages & vk::ShaderStageFlagBits::eFragment) ? 1
                              : (stages & vk::ShaderStageFlagBits::eGeometry) ? 2
                                                                              : -1;
            if (stage < 0 || ids[stage] == 0) {
                continue;
            }
            {
                std::scoped_lock lock{g_stats_mutex};
                if (g_shader_stats[stage].contains(ids[stage])) {
                    continue;
                }
            }
            ShaderStats s;
            const auto statistics = device.getPipelineExecutableStatisticsKHR(
                vk::PipelineExecutableInfoKHR{.pipeline = pipeline, .executableIndex = i});
            for (const auto& statistic : statistics) {
                u64 value = 0;
                switch (statistic.format) {
                case vk::PipelineExecutableStatisticFormatKHR::eBool32:
                    value = statistic.value.b32;
                    break;
                case vk::PipelineExecutableStatisticFormatKHR::eInt64:
                    value = static_cast<u64>(statistic.value.i64);
                    break;
                case vk::PipelineExecutableStatisticFormatKHR::eUint64:
                    value = statistic.value.u64;
                    break;
                case vk::PipelineExecutableStatisticFormatKHR::eFloat64:
                    value = static_cast<u64>(statistic.value.f64);
                    break;
                default:
                    break;
                }
                const std::string_view name{statistic.name.data()};
                if (name == "Instruction count") {
                    s.instructions = value;
                } else if (name == "Static cycle count") {
                    s.cycles = value;
                } else if (name == "Number of GPRs") {
                    s.gprs = value;
                } else if (name == "Max warps/SM") {
                    s.warps = value;
                } else if (name == "Spills to memory") {
                    s.spills = value;
                } else if (name == "Fills from memory") {
                    s.fills = value;
                } else if (name == "Code size") {
                    s.code = value;
                }
            }
            std::scoped_lock lock{g_stats_mutex};
            g_shader_stats[stage].emplace(ids[stage], s);
        }
    } catch (const vk::SystemError& err) {
        static std::atomic<bool> warned{false};
        if (!warned.exchange(true)) {
            std::printf("mh4g-shader: no statistics (%s)\n", err.what());
            std::fflush(stdout);
        }
    }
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
         '#include <atomic>\n'
         '#include <mutex>\n'
         '#include <optional>\n'
         '#include <string>\n'
         '#include <string_view>\n'
         '#include <unordered_map>\n'
         '#include <unordered_set>\n'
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
         "#ifdef DEKOPON_PROFILING\n"
         "#include <string> // MH4 Genesis S4-06\n"
         "#endif\n"
         "\n"
         "namespace Vulkan {\n"
         "\n"
         "#ifdef DEKOPON_PROFILING\n"
         "// MH4 Genesis S3-10: GPU time of each render pass, by the size of its render area (shadow\n"
         "// passes apart), reported every 10 s as mh4g-gpu-rt. The worker thread calls both while it\n"
         "// records a command buffer (RenderManager's BeginRendering and EndRendering).\n"
         "void GpuPassBegin(vk::CommandBuffer cmdbuf, u32 width, u32 height, bool shadow);\n"
         "void GpuPassEnd(vk::CommandBuffer cmdbuf);\n"
         "\n"
         "// MH4 Genesis S4-02: what tells a draw apart in the draw report (mh4g-gpu-draw): the GPU time\n"
         "// of each draw in a burst of ~1500 consecutive draws every 10 s. The rasterizer fills it on its\n"
         "// thread, and the worker thread calls GpuDrawMark right after recording the draw.\n"
         "struct GpuDrawKey {\n"
         "    u64 vs; // the pipeline's vertex shader id (shader_ids[0])\n"
         "    u64 fs; // fragment shader id (shader_ids[1])\n"
         "    u64 gs_id; // geometry shader id (shader_ids[2], 0: none)\n"
         "    u32 vertices;\n"
         "    u16 viewport_w;\n"
         "    u16 viewport_h;\n"
         "    u8 gs; // with a geometry shader (shader_ids[2] != 0)\n"
         "    u8 indexed;\n"
         "    u8 accelerated; // 0: the software vertex path\n"
         "};\n"
         "void GpuDrawMark(vk::CommandBuffer cmdbuf, const GpuDrawKey& key);\n"
         "\n"
         "// MH4 Genesis S4-02: NAK's statistics of each shader for the draw report (mh4g-shader).\n"
         "// Instance::CreateDevice sets mh4g_shader_stats when VK_KHR_pipeline_executable_properties is\n"
         "// enabled; GraphicsPipeline::Build then asks every pipeline for its statistics and notes them\n"
         "// with the pipeline's three shader ids (vertex, fragment, geometry).\n"
         "inline bool mh4g_shader_stats = false;\n"
         "void NoteShaderStats(vk::Device device, vk::Pipeline pipeline, const u64* ids);\n"
         "\n"
         "// MH4 Genesis S4-06: a fragment shader's features in one line (ShaderDiskCache's\n"
         "// UseFragmentShader, once per shader), printed as mh4g-fs after its statistics.\n"
         "void NoteFragmentFeatures(u64 id, std::string features);\n"
         "#endif\n"),
    ],
    "src/video_core/renderer_vulkan/vk_instance.cpp": [
        ('#include "video_core/renderer_vulkan/vk_platform.h"\n',
         '#include "video_core/renderer_vulkan/vk_platform.h"\n'
         '#ifdef DEKOPON_PROFILING\n'
         '#include <cstdio>\n'
         '#include "video_core/renderer_vulkan/vk_scheduler.h" // MH4 Genesis S4-02\n'
         '#endif\n'),
        ("    const bool has_extended_dynamic_state3 =\n"
         "        add_extension(VK_EXT_EXTENDED_DYNAMIC_STATE_3_EXTENSION_NAME, is_arm || is_qualcomm,\n"
         '                      "extended dynamic state is broken on Qualcomm and ARM drivers");\n',
         "    const bool has_extended_dynamic_state3 =\n"
         "        add_extension(VK_EXT_EXTENDED_DYNAMIC_STATE_3_EXTENSION_NAME, is_arm || is_qualcomm,\n"
         '                      "extended dynamic state is broken on Qualcomm and ARM drivers");\n'
         "#ifdef DEKOPON_PROFILING\n"
         "    // MH4 Genesis S4-02: NAK's statistics of each pipeline stage, for the draw report.\n"
         "    const bool mh4g_executable_properties =\n"
         "        add_extension(VK_KHR_PIPELINE_EXECUTABLE_PROPERTIES_EXTENSION_NAME);\n"
         "#endif\n"),
        ("    try {\n"
         "        device = physical_device.createDeviceUnique(device_chain.get());\n",
         "#ifdef DEKOPON_PROFILING\n"
         "    // MH4 Genesis S4-02: the feature goes at the head of the chain, outside device_chain.\n"
         "    vk::PhysicalDevicePipelineExecutablePropertiesFeaturesKHR mh4g_executable_features{};\n"
         "    if (mh4g_executable_properties &&\n"
         "        physical_device\n"
         "            .getFeatures2<vk::PhysicalDeviceFeatures2,\n"
         "                          vk::PhysicalDevicePipelineExecutablePropertiesFeaturesKHR>()\n"
         "            .get<vk::PhysicalDevicePipelineExecutablePropertiesFeaturesKHR>()\n"
         "            .pipelineExecutableInfo) {\n"
         "        auto& create_info = device_chain.get<vk::DeviceCreateInfo>();\n"
         "        mh4g_executable_features.pipelineExecutableInfo = VK_TRUE;\n"
         "        mh4g_executable_features.pNext = const_cast<void*>(create_info.pNext);\n"
         "        create_info.pNext = &mh4g_executable_features;\n"
         "        mh4g_shader_stats = true;\n"
         "    }\n"
         '    std::printf("mh4g-shader: pipeline statistics %s\\n",\n'
         '                mh4g_shader_stats ? "on" : "unavailable");\n'
         "#endif\n"
         "    try {\n"
         "        device = physical_device.createDeviceUnique(device_chain.get());\n"),
    ],
    "src/video_core/renderer_vulkan/vk_graphics_pipeline.cpp": [
        ('#include "video_core/renderer_vulkan/vk_shader_util.h"\n',
         '#include "video_core/renderer_vulkan/vk_shader_util.h"\n'
         '#ifdef DEKOPON_PROFILING\n'
         '#include "video_core/renderer_vulkan/vk_scheduler.h" // MH4 Genesis S4-02\n'
         '#endif\n'),
        ("    if (fail_on_compile_required) {\n"
         "        pipeline_info.flags |= vk::PipelineCreateFlagBits::eFailOnPipelineCompileRequiredEXT;\n"
         "    }\n",
         "    if (fail_on_compile_required) {\n"
         "        pipeline_info.flags |= vk::PipelineCreateFlagBits::eFailOnPipelineCompileRequiredEXT;\n"
         "    }\n"
         "#ifdef DEKOPON_PROFILING\n"
         "    if (mh4g_shader_stats) {\n"
         "        // MH4 Genesis S4-02: NAK's statistics; Mesa's caches do not key on this flag.\n"
         "        pipeline_info.flags |= vk::PipelineCreateFlagBits::eCaptureStatisticsKHR;\n"
         "    }\n"
         "#endif\n"),
        ("    if (result.result == vk::Result::eSuccess) {\n"
         "        pipeline = std::move(result.value);\n",
         "    if (result.result == vk::Result::eSuccess) {\n"
         "        pipeline = std::move(result.value);\n"
         "#ifdef DEKOPON_PROFILING\n"
         "        if (mh4g_shader_stats) {\n"
         "            NoteShaderStats(instance.GetDevice(), *pipeline, info.state.shader_ids.data());\n"
         "        }\n"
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
        # S4-02: the draw report's key and marks.
        ("namespace {\nconstexpr u32 MinCompactionInputSize = 8 * 1024;\n",
         "#ifdef DEKOPON_PROFILING\n"
         "#include <cstdio>\n"
         "namespace {\n"
         "// MH4 Genesis S4-02: what tells a draw apart in the draw report (GpuDrawMark).\n"
         "GpuDrawKey MakeDrawKey(const PipelineInfo& info, u32 vertices, bool indexed, bool accelerated) {\n"
         "    const auto& vp = info.dynamic_info.viewport;\n"
         "    return GpuDrawKey{\n"
         "        .vs = info.state.shader_ids[0],\n"
         "        .fs = info.state.shader_ids[1],\n"
         "        .gs_id = info.state.shader_ids[2],\n"
         "        .vertices = vertices,\n"
         "        .viewport_w = static_cast<u16>(vp.right > vp.left ? vp.right - vp.left : vp.left - vp.right),\n"
         "        .viewport_h = static_cast<u16>(vp.bottom > vp.top ? vp.bottom - vp.top : vp.top - vp.bottom),\n"
         "        .gs = static_cast<u8>(info.state.shader_ids[2] != 0),\n"
         "        .indexed = static_cast<u8>(indexed),\n"
         "        .accelerated = static_cast<u8>(accelerated),\n"
         "    };\n"
         "}\n"
         "} // Anonymous namespace\n"
         "#endif\n"
         "\n"
         "namespace {\nconstexpr u32 MinCompactionInputSize = 8 * 1024;\n"),
        ("    if (!pipeline_cache.BindPipeline(pipeline_info, wait_built)) {\n"
         "        return true;\n"
         "    }\n"
         "\n"
         "    const DrawParams params = {\n",
         "    if (!pipeline_cache.BindPipeline(pipeline_info, wait_built)) {\n"
         "        return true;\n"
         "    }\n"
         "#ifdef DEKOPON_PROFILING\n"
         "    const GpuDrawKey mh4g_key =\n"
         "        MakeDrawKey(pipeline_info, regs.pipeline.num_vertices, is_indexed, true); // S4-02\n"
         "    {\n"
         "        // MH4 Genesis S5-01: the PICA depth mapping in use, printed when it changes (the first\n"
         "        // 24 times): whether Vulkan's viewport depth range could do what the fragment shaders'\n"
         "        // depth write does (scale and offset within [0, 1], no W-buffer).\n"
         "        static u64 mh4g_last_depthmap = ~u64{0};\n"
         "        static u32 mh4g_depthmap_prints = 0;\n"
         "        const u32 mh4g_range = regs.rasterizer.viewport_depth_range.Value();\n"
         "        const u32 mh4g_near = regs.rasterizer.viewport_depth_near_plane.Value();\n"
         "        const u32 mh4g_wbuf = regs.rasterizer.depthmap_enable.Value() ==\n"
         "                                      Pica::RasterizerRegs::DepthBuffering::WBuffering\n"
         "                                  ? 1u\n"
         "                                  : 0u;\n"
         "        const u64 mh4g_map = (u64{mh4g_range} << 32) | (u64{mh4g_near} << 1) | mh4g_wbuf;\n"
         "        if (mh4g_map != mh4g_last_depthmap && mh4g_depthmap_prints < 24) {\n"
         "            ++mh4g_depthmap_prints;\n"
         "            mh4g_last_depthmap = mh4g_map;\n"
         "            std::printf(\"mh4g-depthmap scale=%.6f offset=%.6f wbuffer=%u\\n\",\n"
         "                        Pica::f24::FromRaw(mh4g_range).ToFloat32(),\n"
         "                        Pica::f24::FromRaw(mh4g_near).ToFloat32(), mh4g_wbuf);\n"
         "            std::fflush(stdout);\n"
         "        }\n"
         "    }\n"
         "#endif\n"
         "\n"
         "    const DrawParams params = {\n"),
        ("    scheduler.Record([this, params](vk::CommandBuffer cmdbuf) {\n",
         "    scheduler.Record([this, params\n"
         "#ifdef DEKOPON_PROFILING\n"
         "                      , mh4g_key\n"
         "#endif\n"
         "    ](vk::CommandBuffer cmdbuf) {\n"),
        ("            cmdbuf.draw(params.vertex_count, 1, 0, 0);\n"
         "        }\n"
         "    });\n",
         "            cmdbuf.draw(params.vertex_count, 1, 0, 0);\n"
         "        }\n"
         "#ifdef DEKOPON_PROFILING\n"
         "        GpuDrawMark(cmdbuf, mh4g_key); // MH4 Genesis S4-02\n"
         "#endif\n"
         "    });\n"),
        ("        scheduler.Record([this, offset = offset, vertex_count](vk::CommandBuffer cmdbuf) {\n"
         "            cmdbuf.bindVertexBuffers(0, stream_buffer.Handle(), offset);\n"
         "            cmdbuf.draw(vertex_count, 1, 0, 0);\n"
         "        });\n",
         "#ifdef DEKOPON_PROFILING\n"
         "        const GpuDrawKey mh4g_key = MakeDrawKey(pipeline_info, vertex_count, false, false);\n"
         "#endif\n"
         "        scheduler.Record([this, offset = offset, vertex_count\n"
         "#ifdef DEKOPON_PROFILING\n"
         "                          , mh4g_key\n"
         "#endif\n"
         "        ](vk::CommandBuffer cmdbuf) {\n"
         "            cmdbuf.bindVertexBuffers(0, stream_buffer.Handle(), offset);\n"
         "            cmdbuf.draw(vertex_count, 1, 0, 0);\n"
         "#ifdef DEKOPON_PROFILING\n"
         "            GpuDrawMark(cmdbuf, mh4g_key); // MH4 Genesis S4-02\n"
         "#endif\n"
         "        });\n"),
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
    # S4-06: each fragment shader's features, for the draw report (mh4g-fs). On top of 0006's edits.
    "src/video_core/renderer_vulkan/vk_shader_disk_cache.cpp": [
        ('#include "video_core/gpu_thread.h" // MH4 Genesis S3-12, S4-02, S4-03\n',
         '#include "video_core/gpu_thread.h" // MH4 Genesis S3-12, S4-02, S4-03\n'
         '#ifdef DEKOPON_PROFILING\n'
         '#include <unordered_set>\n'
         '#include "video_core/renderer_vulkan/vk_scheduler.h" // MH4 Genesis S4-06\n'
         '#endif\n'),
        ("std::optional<std::pair<u64, Shader* const>> ShaderDiskCache::UseFragmentShader(\n",
         r'''#ifdef DEKOPON_PROFILING
namespace {
// MH4 Genesis S4-06: a fragment shader's features in one line, for the draw report (mh4g-fs):
// - tev: the TEV stages that do something (not "replace with the previous stage's result"), and
//   src the sources they read: p primary colour, f and s the lighting's primary and secondary
//   colours, 0 to 3 the texture units (3 the procedural texture), b the combiner buffer, c the
//   constant; tex0 unit 0's type (0 2D, 1 cube, 2 shadow 2D, ...);
// - light: lights, configuration, bump mode, the shadow term, each enabled LUT with its input (0 NH,
//   1 VH, 2 NV, 3 LN, 4 SP, 5 CP), and how many lights use distance attenuation, a spotlight and
//   the shadow; vectors when the vertex shader passes the normal and the tangent;
// - proctex with its noise and filter, fog with its mode, atest the alpha test's function, and
//   shadowpass a shadow map pass.
std::string Mh4gDescribeFs(const FSConfig& config, bool vectors) {
    char text[128];
    std::string out;
    u32 active = 0;
    u32 sources = 0;
    for (const auto& stage : config.texture.tev_stages) {
        const u32 color_op = stage.ops_raw & 0xF;
        const u32 alpha_op = (stage.ops_raw >> 16) & 0xF;
        const u32 color_source = stage.sources_raw & 0xF;
        const u32 alpha_source = (stage.sources_raw >> 16) & 0xF;
        if (color_op == 0 && alpha_op == 0 && color_source == 0xF && alpha_source == 0xF) {
            continue;
        }
        ++active;
        for (u32 i = 0; i < 3; ++i) {
            sources |= 1u << ((stage.sources_raw >> (4 * i)) & 0xF);
            sources |= 1u << ((stage.sources_raw >> (16 + 4 * i)) & 0xF);
        }
    }
    static constexpr std::pair<u32, char> names[] = {{0x0, 'p'}, {0x1, 'f'}, {0x2, 's'},
                                                     {0x3, '0'}, {0x4, '1'}, {0x5, '2'},
                                                     {0x6, '3'}, {0xD, 'b'}, {0xE, 'c'}};
    std::string read;
    for (const auto& [bit, name] : names) {
        if (sources & (1u << bit)) {
            read += name;
        }
    }
    std::snprintf(text, sizeof(text), "tev=%u src=%s tex0=%u", active, read.c_str(),
                  static_cast<u32>(config.texture.texture0_type.Value()));
    out += text;
    const auto& lighting = config.lighting;
    if (lighting.enable) {
        std::snprintf(text, sizeof(text), " light=%u cfg=%u bump=%u shadow=%u luts=",
                      static_cast<u32>(lighting.src_num.Value()),
                      static_cast<u32>(lighting.config.Value()),
                      static_cast<u32>(lighting.bump_mode.Value()),
                      static_cast<u32>(lighting.enable_shadow.Value()));
        out += text;
        const std::pair<const char*, const LutConfig*> luts[] = {
            {"d0", &lighting.lut_d0}, {"d1", &lighting.lut_d1}, {"sp", &lighting.lut_sp},
            {"fr", &lighting.lut_fr}, {"rr", &lighting.lut_rr}, {"rg", &lighting.lut_rg},
            {"rb", &lighting.lut_rb}};
        for (const auto& [name, lut] : luts) {
            if (lut->enable) {
                std::snprintf(text, sizeof(text), "%s:%u,", name,
                              static_cast<u32>(lut->type.Value()));
                out += text;
            }
        }
        u32 atten = 0;
        u32 spot = 0;
        u32 shadowed = 0;
        for (u32 i = 0; i < lighting.src_num && i < lighting.lights.size(); ++i) {
            atten += lighting.lights[i].dist_atten_enable;
            spot += lighting.lights[i].spot_atten_enable;
            shadowed += lighting.lights[i].shadow_enable;
        }
        std::snprintf(text, sizeof(text), " atten=%u spot=%u lshadow=%u vectors=%d", atten, spot,
                      shadowed, vectors ? 1 : 0);
        out += text;
    }
    if (config.proctex.enable) {
        std::snprintf(text, sizeof(text), " proctex noise=%u filter=%u",
                      static_cast<u32>(config.proctex.noise_enable.Value()),
                      static_cast<u32>(config.proctex.lut_filter.Value()));
        out += text;
    }
    const u32 fog = static_cast<u32>(config.texture.fog_mode.Value());
    if (fog != 0) {
        std::snprintf(text, sizeof(text), " fog=%u", fog);
        out += text;
    }
    std::snprintf(text, sizeof(text), " atest=%u",
                  static_cast<u32>(config.framebuffer.alpha_test_func.Value()));
    out += text;
    if (config.framebuffer.shadow_rendering) {
        out += " shadowpass";
    }
    return out;
}
} // Anonymous namespace
#endif

std::optional<std::pair<u64, Shader* const>> ShaderDiskCache::UseFragmentShader(
'''),
        ("    const auto [it, new_shader] = fragment_shaders.try_emplace(fs_config_hash, parent.instance);\n"
         "    auto& shader = it->second;\n"
         "\n"
         "    if (new_shader) {\n"
         '        LOG_NEW_OBJECT(Render_Vulkan, "New FS config {:016X}", fs_config_hash);\n',
         "    const auto [it, new_shader] = fragment_shaders.try_emplace(fs_config_hash, parent.instance);\n"
         "    auto& shader = it->second;\n"
         "#ifdef DEKOPON_PROFILING\n"
         "    // MH4 Genesis S4-06: each fragment shader's features, once, whether it came from the disk\n"
         "    // cache or is new (the rasterizer's thread only).\n"
         "    static std::unordered_set<u64> mh4g_described;\n"
         "    if (mh4g_described.insert(fs_config_hash).second) {\n"
         "        std::string mh4g_text = Mh4gDescribeFs(fs_config, mh4g_vectors);\n"
         "        if (mh4g_knockout != 0) {\n"
         '            mh4g_text += " ko=" + std::to_string(mh4g_knockout);\n'
         "        }\n"
         "        NoteFragmentFeatures(fs_config_hash, std::move(mh4g_text));\n"
         "    }\n"
         "#endif\n"
         "\n"
         "    if (new_shader) {\n"
         '        LOG_NEW_OBJECT(Render_Vulkan, "New FS config {:016X}", fs_config_hash);\n'),
        # S4-06: the ablation A/B (VideoCore::mh4g_fs_knockout): its fragment shaders get keys of
        # their own and stay out of the disk cache, with their pipelines.
        ("    const bool mh4g_vectors = mh4g_fs.first;\n"
         "    const bool mh4g_keep = mh4g_fs.second == 0;\n"
         "    const auto fs_config_hash = fs_config.Hash() ^ mh4g_fs.second;\n",
         "    const bool mh4g_vectors = mh4g_fs.first;\n"
         "#ifdef DEKOPON_PROFILING\n"
         "    // MH4 Genesis S4-06: the parts the ablation A/B leaves out (VideoCore::mh4g_fs_knockout),\n"
         "    // read once, here, under a key of their own that the disk cache does not keep.\n"
         "    const u32 mh4g_knockout = VideoCore::mh4g_fs_knockout.load(std::memory_order_relaxed);\n"
         "    const bool mh4g_keep = mh4g_fs.second == 0 && mh4g_knockout == 0;\n"
         "    const auto fs_config_hash =\n"
         "        fs_config.Hash() ^ mh4g_fs.second ^ (u64{mh4g_knockout} * 0xD6E8FEB86659FD93ull);\n"
         "#else\n"
         "    const bool mh4g_keep = mh4g_fs.second == 0;\n"
         "    const auto fs_config_hash = fs_config.Hash() ^ mh4g_fs.second;\n"
         "#endif\n"),
        ("        parent.shader_workers.QueueWork([fs_config, user, this, &shader, fs_config_hash,\n"
         "                                         mh4g_vectors, mh4g_keep]() {\n"
         "            std::vector<u32> spirv;\n"
         "            Pica::Shader::mh4g_normal_vectors = mh4g_vectors; // MH4 Genesis S4-03\n",
         "        parent.shader_workers.QueueWork([fs_config, user, this, &shader, fs_config_hash,\n"
         "                                         mh4g_vectors, mh4g_keep\n"
         "#ifdef DEKOPON_PROFILING\n"
         "                                         , mh4g_knockout\n"
         "#endif\n"
         "        ]() {\n"
         "            std::vector<u32> spirv;\n"
         "            Pica::Shader::mh4g_normal_vectors = mh4g_vectors; // MH4 Genesis S4-03\n"
         "#ifdef DEKOPON_PROFILING\n"
         "            Pica::Shader::mh4g_fs_knockout = mh4g_knockout; // MH4 Genesis S4-06\n"
         "#endif\n"),
        ("            Pica::Shader::mh4g_normal_vectors = false;\n"
         "\n"
         "            if (user.IsCacheable() && mh4g_keep) {\n",
         "            Pica::Shader::mh4g_normal_vectors = false;\n"
         "#ifdef DEKOPON_PROFILING\n"
         "            Pica::Shader::mh4g_fs_knockout = 0;\n"
         "#endif\n"
         "\n"
         "            if (user.IsCacheable() && mh4g_keep) {\n"),
        ("    if (mh4g_keep && known_graphic_pipelines.emplace(hash).second) {\n",
         "#ifdef DEKOPON_PROFILING\n"
         "    if (mh4g_keep && VideoCore::mh4g_fs_knockout.load(std::memory_order_relaxed) == 0 &&\n"
         "        known_graphic_pipelines.emplace(hash).second) {\n"
         "#else\n"
         "    if (mh4g_keep && known_graphic_pipelines.emplace(hash).second) {\n"
         "#endif\n"),
    ],
    # S4-06: the ablation A/B's knock-outs in the SPIR-V fragment generator (the one the console
    # uses), read from the generating thread.
    "src/video_core/shader/generator/profile.h": [
        ("inline thread_local bool mh4g_normal_vectors = false;\n",
         "inline thread_local bool mh4g_normal_vectors = false;\n"
         "\n"
         "#ifdef DEKOPON_PROFILING\n"
         "// MH4 Genesis S4-06: the parts the fragment shader being generated on this thread leaves out, for\n"
         "// the profiler's ablation A/B (VideoCore::mh4g_fs_knockout's bits). 0 everywhere else.\n"
         "inline thread_local u32 mh4g_fs_knockout = 0;\n"
         "#endif\n"),
    ],
    "src/video_core/shader/generator/spv_fs_shader_gen.cpp": [
        ("// MH4 Genesis S4-03: whether this fragment shader takes the normal and the tangent already\n",
         "// MH4 Genesis S4-06: whether the profiler's ablation A/B leaves this part out of the fragment\n"
         "// shader (Pica::Shader::mh4g_fs_knockout: 1 the lighting's shadow, 2 its LUTs, 4 the fog, 8 the\n"
         "// whole lighting, 16 the procedural texture, 32 only the shadow map's reads, 64 the depth write,\n"
         "// which keeps early depth testing off: S5-01). 128, the copy of a target a draw samples, was\n"
         "// measured in E80 and is now 0006's feedback loop layout. S5-02 (E83): 256 a fixed shadow map\n"
         "// size instead of querying it in every fragment, 512 no byte rounding of each TEV stage's\n"
         "// output (the final colour's stays); E84: 1024 the byte rounding with OpRound, as Dekopon\n"
         "// did before 0006's. Never in other builds.\n"
         "static bool Mh4gKnockedOut([[maybe_unused]] u32 part) {\n"
         "#ifdef DEKOPON_PROFILING\n"
         "    return (Pica::Shader::mh4g_fs_knockout & part) != 0;\n"
         "#else\n"
         "    return false;\n"
         "#endif\n"
         "}\n"
         "\n"
         "// MH4 Genesis S4-03: whether this fragment shader takes the normal and the tangent already\n"),
        ("void FragmentModule::WriteFog() {\n",
         "void FragmentModule::WriteFog() {\n"
         "    if (Mh4gKnockedOut(4)) {\n"
         "        return; // MH4 Genesis S4-06\n"
         "    }\n"),
        # S5-01: knock-out 64 keeps the depth (the fog reads it) but does not write gl_FragDepth, nor
        # declare DepthReplacing, so the GPU can test depth before the shader runs (early-Z). The
        # depth test then uses the rasterized z, not the PICA's scale and offset: wrong on purpose.
        ("    OpStore(gl_frag_depth_id, depth);\n}\n",
         "    if (!Mh4gKnockedOut(64)) { // MH4 Genesis S5-01\n"
         "        OpStore(gl_frag_depth_id, depth);\n"
         "    }\n"
         "}\n"),
        ("    AddExecutionMode(main_func, spv::ExecutionMode::DepthReplacing);\n",
         "    if (!Mh4gKnockedOut(64)) { // MH4 Genesis S5-01\n"
         "        AddExecutionMode(main_func, spv::ExecutionMode::DepthReplacing);\n"
         "    }\n"),
        ("void FragmentModule::WriteLighting() {\n"
         "    if (!config.lighting.enable) {\n",
         "void FragmentModule::WriteLighting() {\n"
         "    if (!config.lighting.enable || Mh4gKnockedOut(8)) { // MH4 Genesis S4-06: 8\n"),
        ("    Id shadow{ConstF32(1.f, 1.f, 1.f, 1.f)};\n"
         "    if (lighting.enable_shadow) {\n",
         "    Id shadow{ConstF32(1.f, 1.f, 1.f, 1.f)};\n"
         "    if (lighting.enable_shadow && !Mh4gKnockedOut(1)) { // MH4 Genesis S4-06: 1\n"),
        ("Id FragmentModule::LookupLightingLUT(Id lut_index, Id index, Id delta) {\n",
         "Id FragmentModule::LookupLightingLUT(Id lut_index, Id index, Id delta) {\n"
         "    if (Mh4gKnockedOut(2)) {\n"
         "        return ConstF32(1.f); // MH4 Genesis S4-06\n"
         "    }\n"),
        ("Id FragmentModule::ProcTexSampler() {\n",
         "Id FragmentModule::ProcTexSampler() {\n"
         "    if (Mh4gKnockedOut(16)) {\n"
         "        return ConstF32(1.f, 1.f, 1.f, 1.f); // MH4 Genesis S4-06\n"
         "    }\n"),
        # S4-06 (E64): the shadow map's four reads alone, with the rest of the shadow's work kept: a
        # constant texel (a mid depth and stencil) instead of each read, so the comparison with the
        # fragment's depth still runs.
        ("        const Id px_texel{OpImageRead(uvec_ids.Get(4), shadow_texture_px, uv)};\n"
         "        const Id px_texel_x{OpCompositeExtract(u32_id, px_texel, 0)};\n",
         "        // MH4 Genesis S4-06: knock-out 32 leaves the read out and keeps the comparison.\n"
         "        const Id px_texel_x{\n"
         "            Mh4gKnockedOut(32)\n"
         "                ? ConstU32(0x00800080u)\n"
         "                : OpCompositeExtract(u32_id,\n"
         "                                     OpImageRead(uvec_ids.Get(4), shadow_texture_px, uv), 0)};\n"),
        # S5-02 (E83): knock-out 256, a fixed size instead of OpImageQuerySize in every fragment: the
        # ceiling of passing the shadow map's size as a uniform. The shadow lands wrong on purpose.
        ("    const Id px_size{OpImageQuerySize(ivec_ids.Get(2), shadow_texture_px)};\n",
         "    // MH4 Genesis S5-02: knock-out 256 takes a fixed size instead of querying it (E83).\n"
         "    const Id px_size{Mh4gKnockedOut(256) ? ConstS32(1024, 1024)\n"
         "                                         : OpImageQuerySize(ivec_ids.Get(2), shadow_texture_px)};\n"),
        # S5-02 (E83): knock-out 512, no byte rounding of each TEV stage's output (the final colour's
        # stays): the ceiling of skipping the redundant ones, as 4u-native does.
        ("        Id color_output{Byteround(AppendColorCombiner(stage.color_op), 3)};\n",
         "        // MH4 Genesis S5-02: knock-out 512 leaves this rounding out (E83).\n"
         "        const Id mh4g_color{AppendColorCombiner(stage.color_op)};\n"
         "        Id color_output{Mh4gKnockedOut(512) ? mh4g_color : Byteround(mh4g_color, 3)};\n"),
        ("            alpha_output = Byteround(AppendAlphaCombiner(stage.alpha_op));\n",
         "            const Id mh4g_alpha{AppendAlphaCombiner(stage.alpha_op)};\n"
         "            alpha_output = Mh4gKnockedOut(512) ? mh4g_alpha : Byteround(mh4g_alpha);\n"),
        # S5-02 (E84): knock-out 1024 rounds with OpRound, as Dekopon did before 0006's Byteround,
        # to A/B the two in one run. On top of 0006's text.
        ("    const Id up{OpFAdd(type, scaled, magic)};\n"
         "    Decorate(up, spv::Decoration::NoContraction);\n"
         "    const Id rounded{OpFSub(type, up, magic)};\n"
         "    Decorate(rounded, spv::Decoration::NoContraction);\n",
         "    // MH4 Genesis S5-02: knock-out 1024 rounds with OpRound, as before (E84).\n"
         "    Id rounded{};\n"
         "    if (Mh4gKnockedOut(1024)) {\n"
         "        rounded = OpRound(type, scaled);\n"
         "    } else {\n"
         "        const Id up{OpFAdd(type, scaled, magic)};\n"
         "        Decorate(up, spv::Decoration::NoContraction);\n"
         "        rounded = OpFSub(type, up, magic);\n"
         "        Decorate(rounded, spv::Decoration::NoContraction);\n"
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
