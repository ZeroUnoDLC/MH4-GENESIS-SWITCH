#include "mh4g_runtime.h"

#include <malloc.h>
#include <unistd.h>

#include <algorithm>
#include <array>
#include <cstdlib>

#include <atomic>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <deque>
#include <memory>
#include <mutex>
#include <span>
#include <string>
#include <vector>

#include "arm_recomp.h"
#include "mh4g_clock.h"
#include "mh4g_hooks.h"
#include "common/settings.h"
#include "common/zstd_compression.h"
#include "core/3ds.h"
#include "core/arm/arm_interface.h"
#include "core/arm/dynarmic/horizon_fastmem.h"
#include "core/core.h"
#include "core/core_timing.h"
#include "core/file_sys/ncch_container.h"
#include "core/frontend/framebuffer_layout.h"
#include "core/hle/service/am/am.h"
#include "core/loader/loader.h"
#include "core/hle/kernel/client_session.h"
#include "core/hle/kernel/kernel.h"
#include "core/hle/kernel/process.h"
#include "core/hle/kernel/svc.h"
#include "core/hle/kernel/thread.h"
#include "core/memory.h"
#include "core/perf_stats.h"
#include "video_core/gpu.h"
#include "video_core/gpu_thread.h"
#include "video_core/renderer_base.h"

#ifdef MH4G_RC_STATS
#include <algorithm>
#include <array>
#include <iterator>
#include <unordered_map>
#include <vector>

// Diagnostic code library: upstream's RC_CALL_COUNTS and patches/0003-recomp-runtime-stats.patch.
extern "C" u32 rc_call_counts(u32* out, u32 max);
extern "C" u32 rc_stat_counts(u64* out, u32 max);
// Host-side costs of the recompiled code (patches/0002-mh4u-port-switch.patch, S2-13).
extern "C" unsigned mh4g_host_stats(u64* out, unsigned max);
#endif

#ifdef __SWITCH__
// newlib's sbrk range, which libnx sets to the heap hbloader hands the NRO (its heap override:
// what remains of the application's budget after the NRO itself is loaded, E15 and E21).
extern "C" char* fake_heap_start;
extern "C" char* fake_heap_end;
#endif

namespace MH4G {

namespace {

constexpr std::size_t MIB = 1024 * 1024;

/// The heap in MiB: in use (what malloc has handed out) and total (0 off Horizon).
struct Heap {
    std::size_t in_use;
    std::size_t total;
};

Heap ReadHeap() {
    const struct mallinfo info = mallinfo();
    std::size_t total = 0;
#ifdef __SWITCH__
    total = static_cast<std::size_t>(fake_heap_end - fake_heap_start);
#endif
    return {info.uordblks / MIB, total / MIB};
}

#ifdef MH4G_RC_STATS
// Same order as the RC_STAT_* enum of patches/0003-recomp-runtime-stats.patch.
constexpr const char* STAT_NAMES[] = {"mem",    "slow_read", "slow_write", "icall", "ic_miss",
                                      "lookup", "budget",    "svc",        "vfp",   "fpscr_set"};
constexpr u32 STAT_COUNT = static_cast<u32>(std::size(STAT_NAMES));
constexpr auto STATS_INTERVAL = std::chrono::seconds(10);
constexpr std::size_t HOT_COUNT = 20;
// Same layout as the HostStat enum of patches/0002: seven counters, then one per SVC number.
enum HostStat : u32 {
    HOST_SLOW_NS,
    HOST_SLOW_N,
    HOST_SVC_NS,
    HOST_SVC_KERNEL_NS,
    HOST_SVC_N,
    HOST_YIELDS,
    HOST_EXECUTES,
    HOST_STAT_COUNT
};
constexpr u32 HOST_SVC_IDS = 128;
constexpr u32 HOST_COUNTERS = HOST_STAT_COUNT + HOST_SVC_IDS;
constexpr std::size_t TOP_SVCS = 8;

struct StatsWindow {
    std::chrono::steady_clock::time_point wall{};
    s64 guest_us = -1; // -1: no baseline yet
    std::array<u64, STAT_COUNT> events{};
    std::array<u64, HOST_COUNTERS> host{};
    std::unordered_map<u32, u32> calls; // guest function address -> calls so far
};
StatsWindow g_stats;

/// The host-side line: time and count of the slow memory path and of the SVC path (with the
/// kernel's part), fiber switches and slices per VBlank, then the most frequent SVC numbers.
void PrintHostStats(const std::array<u64, HOST_COUNTERS>& now,
                    const std::array<u64, HOST_COUNTERS>& before, double vblanks) {
    const auto delta = [&](u32 i) { return static_cast<double>(now[i] - before[i]); };
    const double slow_n = delta(HOST_SLOW_N);
    const double svc_n = delta(HOST_SVC_N);
    const double svc_ns = delta(HOST_SVC_NS);
    const double kernel_ns = delta(HOST_SVC_KERNEL_NS);
    std::printf("host slow/vb=%.0f slow_us/vb=%.1f slow_ns_each=%.0f svc/vb=%.0f svc_us/vb=%.1f "
                "kernel_us/vb=%.1f svc_overhead_ns_each=%.0f yields/vb=%.0f slices/vb=%.0f\n",
                slow_n / vblanks, delta(HOST_SLOW_NS) / vblanks / 1000.0,
                slow_n ? delta(HOST_SLOW_NS) / slow_n : 0.0, svc_n / vblanks,
                svc_ns / vblanks / 1000.0, kernel_ns / vblanks / 1000.0,
                svc_n ? (svc_ns - kernel_ns) / svc_n : 0.0, delta(HOST_YIELDS) / vblanks,
                delta(HOST_EXECUTES) / vblanks);
    std::vector<std::pair<double, u32>> svcs; // (calls in this window, SVC number)
    for (u32 id = 0; id < HOST_SVC_IDS; ++id) {
        const double n = delta(HOST_STAT_COUNT + id);
        if (n > 0) {
            svcs.emplace_back(n, id);
        }
    }
    const std::size_t top = std::min(TOP_SVCS, svcs.size());
    std::partial_sort(svcs.begin(), svcs.begin() + static_cast<std::ptrdiff_t>(top), svcs.end(),
                      [](const auto& a, const auto& b) { return a.first > b.first; });
    std::printf("svcs");
    for (std::size_t i = 0; i < top; ++i) {
        std::printf(" %02X=%.0f", svcs[i].second, svcs[i].first / vblanks);
    }
    std::printf(" (per vblank)\n");
}

/// Every 10 s of wall time, prints what the recompiled code did per guest VBlank since the last
/// print: calls into translated functions, the event counters and the hottest functions (S2-12).
void PrintStats(Core::System& system) {
    const auto wall = std::chrono::steady_clock::now();
    if (g_stats.guest_us >= 0 && wall - g_stats.wall < STATS_INTERVAL) {
        return;
    }
    const s64 guest_us = system.CoreTiming().GetGlobalTimeUs().count();
    std::array<u64, STAT_COUNT> events{};
    const u32 stat_count = rc_stat_counts(events.data(), STAT_COUNT);
    std::array<u64, HOST_COUNTERS> host{};
    const unsigned host_count = mh4g_host_stats(host.data(), HOST_COUNTERS);
    std::vector<u32> pairs(2 * static_cast<std::size_t>(rc_call_counts(nullptr, 0)) + 64);
    const u32 functions = rc_call_counts(pairs.data(), static_cast<u32>(pairs.size() / 2));
    std::vector<std::pair<u32, u32>> deltas; // (calls in this window, address)
    u64 calls = 0;
    for (u32 i = 0; i < functions && 2 * i + 1 < pairs.size(); ++i) {
        const u32 address = pairs[2 * i];
        const u32 count = pairs[2 * i + 1];
        u32& last = g_stats.calls[address];
        const u32 delta = count - last; // unsigned: survives one wrap per window
        last = count;
        calls += delta;
        if (delta != 0) {
            deltas.emplace_back(delta, address);
        }
    }
    const bool baseline = g_stats.guest_us < 0;
    const double vblanks = static_cast<double>(guest_us - g_stats.guest_us) * 1e-6 *
                           SCREEN_REFRESH_RATE;
    const double seconds = std::chrono::duration<double>(wall - g_stats.wall).count();
    const auto previous = g_stats.events;
    const auto previous_host = g_stats.host;
    g_stats.wall = wall;
    g_stats.guest_us = guest_us;
    g_stats.events = events;
    g_stats.host = host;
    if (baseline || vblanks <= 0.0) {
        return;
    }
    if (stat_count != STAT_COUNT || host_count != HOST_COUNTERS) {
        std::printf("stats: counters differ: code library %u (runtime expects %u), host %u (%u)\n",
                    stat_count, STAT_COUNT, host_count, HOST_COUNTERS);
    }
    std::printf("stats wall_s=%.1f vblanks=%.0f functions=%u calls/vb=%.0f", seconds, vblanks,
                functions, static_cast<double>(calls) / vblanks);
    for (u32 i = 0; i < STAT_COUNT; ++i) {
        std::printf(" %s/vb=%.0f", STAT_NAMES[i],
                    static_cast<double>(events[i] - previous[i]) / vblanks);
    }
    std::printf("\n");
    PrintHostStats(host, previous_host, vblanks);
    const std::size_t hot = std::min(HOT_COUNT, deltas.size());
    std::partial_sort(deltas.begin(), deltas.begin() + static_cast<std::ptrdiff_t>(hot),
                      deltas.end(), [](const auto& a, const auto& b) { return a.first > b.first; });
    for (std::size_t i = 0; i < hot; ++i) {
        std::printf("hot %02zu f_%08x calls/vb=%.0f share=%.1f%%\n", i + 1, deltas[i].second,
                    static_cast<double>(deltas[i].first) / vblanks,
                    calls ? 100.0 * static_cast<double>(deltas[i].first) / static_cast<double>(calls)
                          : 0.0);
    }
    std::fflush(stdout);
}
#endif

enum class Cpu { Default, Jit, Recomp };

Cpu g_cpu = Cpu::Default;
bool g_trace = false;
bool g_exit = false;
bool g_perf = false;
// Dekopon's async GPU thread is on for every run of the hybrid (ADR-002, step 2); --sync-gpu turns
// it off to compare, and --async-gpu (S2-16) is still accepted. It holds for this run only: the
// user's value comes back once the GPU exists, because the menus write the settings to config.ini
// when they close.
bool g_sync_gpu = false;
bool g_restore_async_gpu = false;
bool g_saved_async_gpu = false;
// --async-shaders (S2-24): Dekopon's async shader compilation for this run, restored the same way.
// The renderer and its pipeline cache copy the setting when they are built, inside System::Load.
bool g_async_shaders = false;
bool g_saved_async_shaders = false;
// Dekopon's fastmem arena (ADR-003), for this run and restored the same way. With --cpu recomp it
// is on (S3-02, M1: the recompiled code reaches guest RAM through it); --fastmem turns it on for
// any CPU (S3-01) and --no-fastmem off, to compare. Dekopon reads the setting only inside
// System::Load, when it builds the memory (MemorySystem, aliasable guest RAM) and the arena
// (EnableFastmem).
enum class Fastmem { Default, On, Off };
Fastmem g_fastmem = Fastmem::Default;
bool g_set_fastmem = false;
bool g_saved_fastmem = false;
std::size_t g_arena_pages = 0;
unsigned g_arena_check = 0;
// S3-03: the game frames already printed, and when the last of them ended (VideoCore::GameFrames).
u64 g_frames_seen = 0;
u64 g_last_frame_ns = 0;
// S3-07: the presented VBlanks already printed, and when the last of them was (VideoCore::Presents).
u64 g_presents_seen = 0;
u64 g_last_present_ns = 0;
// S3-07: system calls that kept the host busy for SLOW_SVC_NS or more since the last report, kept
// on the emulation thread, which also prints them.
constexpr u64 SLOW_SVC_NS = 4'000'000;
struct SlowSvc {
    u32 imm;
    u32 us;
    u32 header;   // IPC: the reply's header, with the command id in its top half
    u32 word2;    // IPC: the reply's third word (the bytes read, for fs File::Read)
    char name[48]; // IPC: the client session's name (the service, or what Dekopon names a file)
};
std::array<SlowSvc, 32> g_slow_svcs{};
std::size_t g_slow_count = 0;
std::size_t g_slow_dropped = 0;
// S3-06: hooks on the game's own functions (mh4g_hooks.h), which --fps-cap, --no-filters and --ab
// ask for; with none of them the hook points stay empty.
bool g_want_hooks = false;
bool g_hooks_on = false;
float g_fps_cap = 0;     // --fps-cap N: the game's frame cap (0: its own)
bool g_no_filters = false; // --no-filters: skip the heavy post-processing passes
// --ab S: every S seconds of wall time, the next of four states, for an A/B on the console without
// touching a menu. Bit 0 is the pacing: 0 keeps the user's CPU Clock and the game's own cap; 1 puts
// CPU Clock at 100 % and the cap at AB_CAP. Bit 1 skips the heavy filters. clk, cap, fxd/fxs and ab
// in the perf line say which state each second was in.
int g_ab_seconds = 0;
bool g_ab_started = false;
int g_ab_state = 0;
int g_ab_clock = 100;
std::chrono::steady_clock::time_point g_ab_since{};
constexpr float AB_CAP = 59.831f / 2; // two VBlanks of the emulated LCD a frame
// --ab-states (S3-10): --ab's states instead of the four above, as clk/cap/filters[/gs[/mul]]
// separated by commas: clk 0 is the user's CPU Clock, cap 0 the game's own, filters 1 drawn and 0
// skipped, gs (S3-12) the quaternion geometry shader: 1 Dekopon's, 0 none, 2 none with the normal
// and the tangent instead of the quaternion (S4-03, the default since E59), -1 the run's own, mul
// (S4-02) the vertex shaders' multiplication: 0 plain, 1 the PICA's rule, 2 zero, -1 the run's own.
// ko (S4-06, profiler builds): the parts the fragment shaders leave out for the ablation A/B, as
// VideoCore::mh4g_fs_knockout's bits (0 none). b1 (S5-06): the bottom screen at scale 1 above 1x
// (VideoCore::mh4g_bottom_1x): 1 on, 0 off, -1 the run's own. gpu (S5-01, E79): the Switch's GPU
// clock in MHz, 0 the system's, -1 the run's own (--gpu-clock). fl (S5-01g, E80): a draw that samples
// its own color target reads it in place, in the feedback loop layout (VideoCore::mh4g_feedback_loop):
// 1 on, 0 the copy, -1 the run's own (--no-feedback-loop).
struct AbState {
    int clock;
    float cap;
    bool filters;
    int gs;
    int mul;
    unsigned knockout = 0;
    int bottom = -1;
    int gpu = -1;
    int feedback = -1;
};
std::vector<AbState> g_ab_states = {{0, 0.0f, true, -1, -1},
                                    {100, AB_CAP, true, -1, -1},
                                    {0, 0.0f, false, -1, -1},
                                    {100, AB_CAP, false, -1, -1}};
// --ab-res N[,N...] (S3-12, a list since S4-03): --ab only while the internal resolution is one of
// them, as a bit per resolution (0: always).
unsigned g_ab_res = 0;
int g_cpu_clock = 0; // --cpu-clock N (S3-12): the CPU Clock of the run (0: the user's)
bool g_no_gs = false; // --no-gs (S3-12): without the quaternion geometry shader
bool g_dekopon_gs = false; // --dekopon-gs (S4-03): Dekopon's quaternion geometry shader
// S5-06: the bottom screen at scale 1, on by default from 3x (E74); --no-bottom-1x turns it off,
// --bottom-1x-from N applies it from Nx, and --bottom-1x from 2x.
bool g_bottom_1x = true;
u32 g_bottom_min = 3;
// S5-01g (E80): a draw that samples its own color target reads it in place (feedback loop layout);
// --no-feedback-loop goes back to Dekopon's copy.
bool g_feedback_loop = true;
// S3-05: whether the NRO was launched with any option after the game's path; without one, the
// production defaults apply to the recompiled game (BeforeLoad), and --perf reports every
// g_perf_period seconds into a file on the SD card.
bool g_any_option = false;
bool g_production = false;
int g_perf_period = 1;
constexpr const char* kProductionLog = "sdmc:/switch/dekopon/mh4g-perf.log";
// S5-01 (E79): the Switch's GPU clock, through clkrst (mh4g_clock.h). Dekopon only raises the CPU's
// while it loads (CpuBoostScope); the GPU keeps the system's profile. --gpu-clock N sets N MHz for
// the run (0: the system's), at most kGpuMaxMhz, sys-clk's cap in handheld mode.
constexpr int kGpuMaxMhz = 460;
int g_gpu_mhz = 0;
int g_gpu_want = 0;              // the MHz asked for now (0: the system's)
std::uint32_t g_gpu_system_hz = 0; // the system's clock, read before the first change
bool g_clock_open = false;
unsigned g_gpu_reapplied = 0;    // times the clock was found changed and set again
std::chrono::steady_clock::time_point g_clock_checked{};

/// S4-03: the geometry shader the run uses outside --ab: 0 none, 1 Dekopon's, 2 the vectors.
int BaseGs() {
    return g_no_gs ? 0 : g_dekopon_gs ? 1 : VideoCore::GsVectors;
}

/// S4-03: the geometry shader in force (VideoCore::mh4g_gs).
int GsNow() {
    return VideoCore::mh4g_gs.load(std::memory_order_relaxed);
}

const char* GsName(int gs) {
    return gs == 0 ? "off" : gs == 2 ? "vectors" : "on";
}
int g_mul = -1; // --mul (S4-02): VideoCore::mh4g_mul for the run (-1: the user's setting)
// --shots LIST (S4-02): the seconds after each --ab switch at which both screens are captured and
// sent to the PC on stdout (mh4g-shot), so the states' images can be compared there.
std::vector<int> g_shot_at;
std::size_t g_shot_next = 0; // the next of g_shot_at in the current --ab state
// --shots-test render|send: half of --shots, to find which half breaks: the renderer's capture
// with its pixels dropped (1), or the sender with synthetic pixels and no capture (2).
int g_shot_test = 0;

/// S4-02: the name of a VideoCore::mh4g_mul mode, as --mul takes it.
const char* MulName(int mode) {
    switch (mode) {
    case 0:
        return "plain";
    case 1:
        return "rule";
    case 2:
        return "zero";
    default:
        return "setting";
    }
}

bool ParseAbStates(const char* text) {
    std::vector<AbState> states;
    const char* p = text;
    while (*p != '\0') {
        AbState state{};
        int filters = 1;
        int gs = -1;
        int mul = -1;
        unsigned knockout = 0;
        int bottom = -1;
        int gpu = -1;
        int feedback = -1;
        int used = 0;
        if (std::sscanf(p, "%d/%f/%d/%d/%d/%u/%d/%d/%d%n", &state.clock, &state.cap, &filters,
                        &gs, &mul, &knockout, &bottom, &gpu, &feedback, &used) == 9) {
            // all nine fields
        } else if (std::sscanf(p, "%d/%f/%d/%d/%d/%u/%d/%d%n", &state.clock, &state.cap, &filters,
                               &gs, &mul, &knockout, &bottom, &gpu, &used) == 8) {
            // eight fields (a failed nine-field read sets neither feedback nor used)
        } else if (std::sscanf(p, "%d/%f/%d/%d/%d/%u/%d%n", &state.clock, &state.cap, &filters, &gs,
                               &mul, &knockout, &bottom, &used) == 7) {
            // seven fields (a failed eight-field read sets neither gpu nor used)
        } else if (std::sscanf(p, "%d/%f/%d/%d/%d/%u%n", &state.clock, &state.cap, &filters, &gs,
                               &mul, &knockout, &used) == 6) {
            // six fields (a failed seven-field read sets neither bottom nor used)
        } else if (std::sscanf(p, "%d/%f/%d/%d/%d%n", &state.clock, &state.cap, &filters, &gs,
                               &mul, &used) != 5) {
            knockout = 0;
            mul = -1;
            used = 0;
            if (std::sscanf(p, "%d/%f/%d/%d%n", &state.clock, &state.cap, &filters, &gs, &used) !=
                4) {
                gs = -1;
                used = 0;
                if (std::sscanf(p, "%d/%f/%d%n", &state.clock, &state.cap, &filters, &used) != 3) {
                    return false;
                }
            }
        }
        state.filters = filters != 0;
        state.gs = gs >= 0 && gs <= 2 ? gs : -1;
        state.mul = mul >= 0 && mul <= 2 ? mul : -1;
        state.knockout = knockout;
        state.bottom = bottom >= 0 && bottom <= 1 ? bottom : -1;
        state.gpu = gpu >= 0 ? std::min(gpu, kGpuMaxMhz) : -1;
        state.feedback = feedback >= 0 && feedback <= 1 ? feedback : -1;
        states.push_back(state);
        p += used;
        if (*p == ',') {
            ++p;
        } else if (*p != '\0') {
            return false;
        }
    }
    if (states.empty()) {
        return false;
    }
    g_ab_states = std::move(states);
    return true;
}
// --no-vsync (S2-19): the swapchain behaves as if VSync were off; profiler builds only.
bool g_no_vsync = false;
bool g_guest_exited = false;
std::chrono::steady_clock::time_point g_last_perf{};
bool g_have_start = false;
u64 g_start_ticks = 0;

constexpr u32 SVC_EXIT_PROCESS = 0x03;
constexpr u32 SVC_OUTPUT_DEBUG_STRING = 0x3D;
constexpr s32 MAX_DEBUG_STRING = 0x1000;

/// Prints the guest's svcOutputDebugString text and, with --trace, each system call in
/// mh4u_runner's --svc-trace format: thread, number, pc, lr, r0-r3 and ticks since the first.
void ObserveSvc(Core::System& system, u32 imm) {
    auto& cpu = system.GetRunningCore();
    if (imm == SVC_OUTPUT_DEBUG_STRING) {
        const u32 address = cpu.GetReg(0);
        const s32 length = static_cast<s32>(cpu.GetReg(1));
        if (length > 0 && length <= MAX_DEBUG_STRING) {
            std::string text(static_cast<std::size_t>(length), '\0');
            system.Memory().ReadBlock(*system.Kernel().GetCurrentProcess(), address, text.data(),
                                      text.size());
            std::printf("OutputDebugString: %s\n", text.c_str());
        }
    }
    if (g_trace) {
        const u64 now = system.CoreTiming().GetGlobalTicks();
        if (!g_have_start) {
            g_start_ticks = now;
            g_have_start = true;
        }
        const auto* thread = system.Kernel().GetCurrentThreadManager().GetCurrentThread();
        std::printf("svc %u %02X pc=%08X lr=%08X %08X %08X %08X %08X t=%lld\n",
                    thread ? thread->GetThreadId() : 0u, imm, cpu.GetReg(15), cpu.GetReg(14),
                    cpu.GetReg(0), cpu.GetReg(1), cpu.GetReg(2), cpu.GetReg(3),
                    static_cast<long long>(now - g_start_ticks));
    }
    if (imm == SVC_EXIT_PROCESS) {
        g_guest_exited = true;
        std::printf("mh4g: guest exited\n");
    }
    std::fflush(stdout);
}

/// Says on stdout whether the fastmem arena exists (Dekopon only logs it to the SD card) and how
/// many guest pages it mirrors: those the recompiled code reaches through it (ADR-003 M1). After
/// the first call, only when the count changed.
void PrintArena(Core::System& system, bool first) {
    const auto process = system.Kernel().GetCurrentProcess();
    const std::uintptr_t base =
        process ? system.Memory().GetFastmemBase(*process->vm_manager.page_table) : 0;
    const u8* const pages = base ? Core::HorizonFastmem::ActiveArenaPages() : nullptr;
    std::size_t mirrored = 0;
    if (pages) {
        for (std::size_t p = 0; p < Memory::PAGE_TABLE_NUM_ENTRIES; ++p) {
            mirrored += pages[p] != 0;
        }
    }
    if (!first && mirrored == g_arena_pages) {
        return;
    }
    g_arena_pages = mirrored;
    std::printf("mh4g: fastmem arena %s, base 0x%llx, %zu pages mirrored (%zu MiB)%s\n",
                base ? "active" : "NOT active", static_cast<unsigned long long>(base), mirrored,
                mirrored / 256, g_cpu == Cpu::Recomp && pages ? ", used by the recompiled code" : "");
    std::fflush(stdout);
}

/// S3-03: one line with the game frames that ended since the previous one, as intervals in units
/// of 10 us (tools/frame_times.py --log), printed right after each perf line. `lost=N` if more
/// than the 1024 frames of the ring ended in between.
void PrintFrameTimes() {
    const VideoCore::GameFrames& frames = VideoCore::GetGameFrames();
    constexpr u64 ring = std::size(frames.end_ns);
    std::string line = "mh4g-ft";
    u64 first = g_frames_seen;
    if (frames.count - first > ring) {
        line += " lost=" + std::to_string(frames.count - first - ring);
        first = frames.count - ring;
        g_last_frame_ns = 0;
    }
    char number[24];
    for (u64 i = first; i < frames.count; ++i) {
        const u64 end = frames.end_ns[i % ring];
        if (g_last_frame_ns != 0) {
            std::snprintf(number, sizeof(number), " %llu",
                          static_cast<unsigned long long>((end - g_last_frame_ns + 5000) / 10000));
            line += number;
        }
        g_last_frame_ns = end;
    }
    g_frames_seen = frames.count;
    std::puts(line.c_str());
}

/// S3-07: where loads went since the previous report (tools/load_report.py). `mh4g-load` gives
/// calls/milliseconds of the rasterizer cache's work on the GPU thread (val: surfaces validated,
/// up: uploads with their KiB, staging wait, decode and longest one, dl: downloads, new: surfaces
/// created) and of the emulation thread waiting for the GPU thread (sync). `mh4g-pt` gives the
/// presented VBlanks and the gaps of more than 25 ms between them, in ms. Then one `mh4g-svc` per
/// slow system call.
void PrintLoad() {
    using VideoCore::LoadStat;
    const auto take = [](LoadStat stat) { return VideoCore::TakeLoadStat(stat); };
    const auto ms = [](u64 ns) { return static_cast<double>(ns) / 1e6; };
    const auto ull = [](u64 v) { return static_cast<unsigned long long>(v); };
    const u64 val = take(LoadStat::Validates), val_ns = take(LoadStat::ValidateNs);
    const u64 up = take(LoadStat::Uploads), up_ns = take(LoadStat::UploadNs);
    const u64 up_bytes = take(LoadStat::UploadBytes), staging_ns = take(LoadStat::StagingNs);
    const u64 decode_ns = take(LoadStat::DecodeNs), up_max_ns = take(LoadStat::UploadMaxNs);
    const u64 dl = take(LoadStat::Downloads), dl_ns = take(LoadStat::DownloadNs);
    const u64 created = take(LoadStat::Creates), create_ns = take(LoadStat::CreateNs);
    const u64 syncs = take(LoadStat::Syncs), sync_ns = take(LoadStat::SyncNs);
    std::printf("mh4g-load val=%llu/%.1f up=%llu/%.1f kib=%llu stage=%.1f dec=%.1f max=%.1f "
                "dl=%llu/%.1f new=%llu/%.1f sync=%llu/%.1f\n",
                ull(val), ms(val_ns), ull(up), ms(up_ns), ull(up_bytes / 1024), ms(staging_ns),
                ms(decode_ns), ms(up_max_ns), ull(dl), ms(dl_ns), ull(created), ms(create_ns),
                ull(syncs), ms(sync_ns));
    // S5-06: the bottom screen's draws at scale 1 and the changes of surface they cause, which
    // the design expects at about two a game frame.
    const u64 bottom_draws = take(LoadStat::BottomDraws);
    const u64 bottom_switches = take(LoadStat::BottomSwitches);
    const u64 bottom_creates = take(LoadStat::BottomCreates);
    if (bottom_draws != 0 || bottom_switches != 0 || bottom_creates != 0) {
        std::printf("mh4g-b1 draws=%llu switches=%llu creates=%llu\n", ull(bottom_draws),
                    ull(bottom_switches), ull(bottom_creates));
    }
    // S5-01: the copies draws that sample their own target make (Surface::CopyImageView), which
    // end the render pass and copy the whole image first, and since E80 the draws that read the
    // target in place instead, in the feedback loop layout (loops).
    const u64 fb_copies = take(LoadStat::FeedbackCopies);
    const u64 fb_pixels = take(LoadStat::FeedbackPixels);
    const u64 fb_loops = take(LoadStat::FeedbackLoops);
    if (fb_copies != 0 || fb_loops != 0) {
        std::printf("mh4g-fb copies=%llu mpix=%.1f loops=%llu\n", ull(fb_copies),
                    static_cast<double>(fb_pixels) / 1e6, ull(fb_loops));
    }
    // The brake's pause counts down one report at a time; at zero the mode applies again.
    u32 pause = VideoCore::mh4g_bottom_pause.load(std::memory_order_relaxed);
    while (pause != 0 && !VideoCore::mh4g_bottom_pause.compare_exchange_weak(
                             pause, pause - 1, std::memory_order_relaxed)) {
    }

    const VideoCore::Presents& presents = VideoCore::GetPresents();
    const u64 count = presents.count.load(std::memory_order_acquire);
    const u64 ring = presents.at.size();
    std::string line = "mh4g-pt n=" + std::to_string(count - g_presents_seen);
    u64 first = g_presents_seen;
    if (count - first > ring) {
        line += " lost=" + std::to_string(count - first - ring);
        first = count - ring;
        g_last_present_ns = 0;
    }
    char number[24];
    for (u64 i = first; i < count; ++i) {
        const u64 at = presents.at[i % ring].load(std::memory_order_relaxed);
        if (g_last_present_ns != 0 && at - g_last_present_ns > 25'000'000) {
            std::snprintf(number, sizeof(number), " %.1f", ms(at - g_last_present_ns));
            line += number;
        }
        g_last_present_ns = at;
    }
    g_presents_seen = count;
    std::puts(line.c_str());

    for (std::size_t i = 0; i < g_slow_count; ++i) {
        const SlowSvc& slow = g_slow_svcs[i];
        std::printf("mh4g-svc id=0x%02x ms=%.1f cmd=0x%04x w2=%u name=%s\n", slow.imm,
                    slow.us / 1000.0, slow.header >> 16, slow.word2, slow.name);
    }
    if (g_slow_dropped != 0) {
        std::printf("mh4g-svc dropped=%zu\n", g_slow_dropped);
    }
    g_slow_count = 0;
    g_slow_dropped = 0;
}

u64 NowNs() {
    return static_cast<u64>(std::chrono::duration_cast<std::chrono::nanoseconds>(
                                std::chrono::steady_clock::now().time_since_epoch())
                                .count());
}

/// S3-06: puts --ab's state in force (see g_ab_seconds), on the emulation thread between RunLoops,
/// where Dekopon's menu would also change the clock. The user's CPU Clock setting is not touched.
/// The CPU Clock the run uses outside --ab: --cpu-clock, else the user's.
int BaseClock() {
    return g_cpu_clock > 0 ? g_cpu_clock
                           : static_cast<int>(Settings::values.cpu_clock_percentage.GetValue());
}

/// S5-01 (E79): the clock in MHz, rounded, from Hz.
unsigned Mhz(std::uint32_t hz) {
    return (hz + 500'000u) / 1'000'000u;
}

/// S5-01: puts the system's GPU clock back (at exit, and when a state asks for the system's).
void RestoreGpu() {
    if (g_gpu_system_hz != 0) {
        Clock::SetRate(Clock::Module::Gpu, g_gpu_system_hz);
    }
}

/// S5-01: asks for `mhz` on the GPU (0: the system's). The system's clock is read before the
/// first change, and put back at exit.
void ApplyGpu(int mhz) {
    g_gpu_want = mhz;
    if (!g_clock_open) {
        return;
    }
    if (mhz > 0) {
        if (g_gpu_system_hz == 0) {
            g_gpu_system_hz = Clock::Rate(Clock::Module::Gpu);
            std::atexit(RestoreGpu);
        }
        if (!Clock::SetRate(Clock::Module::Gpu, static_cast<std::uint32_t>(mhz) * 1'000'000u)) {
            std::printf("mh4g-clk: setting the GPU to %d MHz failed (0x%x)\n", mhz,
                        Clock::LastError());
        }
    } else {
        RestoreGpu();
    }
}

/// S5-01: once a second, on the emulation thread: the system may set its own profile again (a
/// change of performance mode, CPU boost), so a clock asked for is checked and set again.
void StepClock() {
    if (!g_clock_open || g_gpu_want <= 0) {
        return;
    }
    const auto now = std::chrono::steady_clock::now();
    if (now - g_clock_checked < std::chrono::seconds(1)) {
        return;
    }
    g_clock_checked = now;
    const unsigned now_mhz = Mhz(Clock::Rate(Clock::Module::Gpu));
    // The service picks its nearest rate (460 -> 460.8): anything within 20 MHz is the one asked.
    if (now_mhz + 20 < static_cast<unsigned>(g_gpu_want) ||
        now_mhz > static_cast<unsigned>(g_gpu_want) + 20) {
        ++g_gpu_reapplied;
        ApplyGpu(g_gpu_want);
    }
}

void ApplyState(Core::System& system, int clock, float cap, bool filters, int gs, int mul,
                unsigned knockout, int bottom, int gpu, int feedback) {
    ApplyGpu(gpu >= 0 ? gpu : g_gpu_mhz);
    VideoCore::mh4g_feedback_loop.store(feedback >= 0 ? feedback != 0 : g_feedback_loop,
                                        std::memory_order_relaxed);
    g_ab_clock = clock > 0 ? clock
                           : static_cast<int>(Settings::values.cpu_clock_percentage.GetValue());
    system.CoreTiming().UpdateClockSpeed(static_cast<u32>(g_ab_clock));
    Hooks::SetFrameCap(cap);
    Hooks::SetSkipFilters(!filters);
    const int geometry = gs >= 0 ? gs : BaseGs();
    VideoCore::mh4g_gs.store(geometry, std::memory_order_relaxed);
    VideoCore::mh4g_mul.store(mul >= 0 ? mul : g_mul, std::memory_order_relaxed);
    VideoCore::mh4g_fs_knockout.store(knockout, std::memory_order_relaxed);
    VideoCore::mh4g_bottom_1x.store(bottom >= 0 ? bottom != 0 : g_bottom_1x,
                                    std::memory_order_relaxed);
}

/// S5-01g: whether a draw that samples its own color target reads it in place now (the renderer
/// still copies it without VK_EXT_attachment_feedback_loop_layout, or for a target with mipmaps).
bool FeedbackNow() {
    return VideoCore::mh4g_feedback_loop.load(std::memory_order_relaxed);
}

/// S5-06: whether the bottom screen is drawn at scale 1 above 1x now.
bool BottomNow() {
    return VideoCore::mh4g_bottom_1x.load(std::memory_order_relaxed);
}

/// S5-06: b1= in the perf line: 0 off, 1 on, 2 asked for but paused by the brake
/// (VideoCore::mh4g_bottom_pause).
int BottomField() {
    return !BottomNow() ? 0 : VideoCore::mh4g_bottom_pause.load(std::memory_order_relaxed) != 0 ? 2 : 1;
}

/// S4-02: the multiplication the vertex shaders use now (VideoCore::MulMode).
int MulNow() {
    return VideoCore::MulMode(Settings::values.shaders_accurate_mul.GetValue());
}

void ApplyAb(Core::System& system, int state) {
    const AbState& s = g_ab_states[static_cast<std::size_t>(state)];
    g_ab_state = state;
    g_shot_next = 0;
    ApplyState(system, s.clock, s.cap, s.filters, s.gs, s.mul, s.knockout, s.bottom, s.gpu,
               s.feedback);
    std::printf("mh4g: ab state %d: clk=%d cap=%.2f heavy filters %s, geometry shader %s, "
                "multiplication %s, knockout %u, bottom screen %s, GPU %u MHz (asked %d), "
                "own target %s\n",
                state, g_ab_clock, static_cast<double>(Hooks::FrameCap()),
                s.filters ? "drawn" : "skipped", GsName(GsNow()), MulName(MulNow()),
                s.knockout, BottomNow() ? "at 1x" : "at the resolution",
                Mhz(Clock::Rate(Clock::Module::Gpu)), g_gpu_want,
                FeedbackNow() ? "read in place" : "copied");
    std::fflush(stdout);
}

/// Outside --ab (and with --ab-res at another resolution): the run's own settings.
void ApplyBase(Core::System& system) {
    ApplyState(system, BaseClock(), g_fps_cap, !g_no_filters, -1, -1, 0, -1, -1, -1);
    std::printf("mh4g: base state: clk=%d cap=%.2f heavy filters %s, geometry shader %s, "
                "multiplication %s, bottom screen %s, GPU %u MHz (asked %d), own target %s\n",
                g_ab_clock, static_cast<double>(Hooks::FrameCap()),
                g_no_filters ? "skipped" : "drawn", GsName(GsNow()), MulName(MulNow()),
                BottomNow() ? "at 1x" : "at the resolution", Mhz(Clock::Rate(Clock::Module::Gpu)),
                g_gpu_want, FeedbackNow() ? "read in place" : "copied");
    std::fflush(stdout);
}

/// --ab-res: whether --ab runs at this internal resolution.
bool AbAtResolution() {
    const unsigned res = Settings::values.resolution_factor.GetValue();
    return g_ab_res == 0 || (res < 32 && (g_ab_res & (1u << res)) != 0);
}

void StepAb(Core::System& system) {
    if (g_ab_seconds <= 0 || !g_hooks_on) {
        return;
    }
    const auto now = std::chrono::steady_clock::now();
    if (!AbAtResolution()) {
        if (g_ab_started) {
            g_ab_started = false;
            ApplyBase(system);
        }
        return;
    }
    if (!g_ab_started) {
        g_ab_started = true;
        g_ab_since = now;
        ApplyAb(system, 0);
    } else if (now - g_ab_since >= std::chrono::seconds(g_ab_seconds)) {
        g_ab_since = now;
        ApplyAb(system, (g_ab_state + 1) % static_cast<int>(g_ab_states.size()));
    }
}

/// S4-02: a capture of both screens at the internal resolution, top above bottom, in the order
/// RendererVulkan::RenderScreenshot leaves it (BGRA).
struct Shot {
    unsigned id;
    int state; // the --ab state
    int mul;   // VideoCore::mh4g_mul in force
    u32 scale; // the internal resolution
    int at;    // seconds after the --ab switch
    u32 width;
    u32 height;
    u8* pixels; // page-aligned, because the renderer may import it as GPU memory
};

/// The captures the renderer finished (on the GPU thread) and the emulation thread has yet to
/// print.
struct ShotQueue {
    std::mutex mutex;
    std::deque<Shot> shots;
};

ShotQueue& Shots() {
    static ShotQueue queue;
    return queue;
}

std::atomic<bool> g_shot_busy{false}; // a capture requested whose callback has not run yet
unsigned g_shot_id = 0;
constexpr std::size_t SHOT_LINE = 3072;  // base64 characters per mh4g-shotdata line
constexpr std::size_t SHOT_LINES_PER_STEP = 4; // lines printed per AfterRunLoop (~12 KiB)
constexpr std::size_t SHOTS_WAITING = 4; // captures waiting to be sent before new ones are skipped

/// The capture being printed: its zstd frame in base64 and the next character to print. The
/// emulation thread prints it a few lines per AfterRunLoop, so the socket never holds it up.
/// No thread of its own: with a std::thread started here (S4-02c) the process went down as soon
/// as it started, and the crash dump showed NXVK's shader cache writing to an SD the exit had
/// already unmounted (devoptab_list[3], sdmc, null); the capture alone did not (--shots-test).
struct Outgoing {
    unsigned id = 0;
    std::string text;
    std::size_t next = 0;
    bool active = false;
};
Outgoing g_outgoing;

/// Compresses a capture with zstd, prints its `mh4g-shot` line and keeps its base64 text for
/// StepSend. Once per capture, on the emulation thread: a few ms at 1x, a few tens at 2x.
void EncodeShot(const Shot& shot) {
    const std::size_t raw = std::size_t{shot.width} * shot.height * 4;
    const std::vector<u8> packed =
        Common::Compression::CompressDataZSTD(std::span<const u8>(shot.pixels, raw), 1);
    std::free(shot.pixels);
    if (packed.empty()) {
        std::printf("mh4g-shot %u: zstd failed\n", shot.id);
        std::fflush(stdout);
        return;
    }
    static constexpr char DIGITS[] =
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    std::string& text = g_outgoing.text;
    text.clear();
    text.reserve((packed.size() + 2) / 3 * 4);
    for (std::size_t i = 0; i < packed.size(); i += 3) {
        const std::size_t left = packed.size() - i;
        const u32 word = (u32{packed[i]} << 16) | (left > 1 ? u32{packed[i + 1]} << 8 : 0) |
                         (left > 2 ? u32{packed[i + 2]} : 0);
        text += DIGITS[(word >> 18) & 63];
        text += DIGITS[(word >> 12) & 63];
        text += left > 1 ? DIGITS[(word >> 6) & 63] : '=';
        text += left > 2 ? DIGITS[word & 63] : '=';
    }
    g_outgoing.id = shot.id;
    g_outgoing.next = 0;
    g_outgoing.active = true;
    std::printf("mh4g-shot %u ab=%d mul=%d res=%u at=%d w=%u h=%u raw=%zu zstd=%zu lines=%zu\n",
                shot.id, shot.state, shot.mul, shot.scale, shot.at, shot.width, shot.height, raw,
                packed.size(), (text.size() + SHOT_LINE - 1) / SHOT_LINE);
    std::fflush(stdout);
}

/// --shots, on the emulation thread after StepShots: prints SHOT_LINES_PER_STEP `mh4g-shotdata`
/// lines of the capture in progress and `mh4g-shotend` after its last one, or else takes the
/// next finished capture from the queue (tools/mh4g_shots.py turns them into PNGs).
void StepSend() {
    if (!g_outgoing.active) {
        Shot shot{};
        {
            std::scoped_lock lock{Shots().mutex};
            if (Shots().shots.empty()) {
                return;
            }
            shot = Shots().shots.front();
            Shots().shots.pop_front();
        }
        EncodeShot(shot);
        return;
    }
    const std::string& text = g_outgoing.text;
    std::string line;
    // One write per line, straight to the descriptor nxlink redirected: other threads' buffered
    // printfs may leave in several writes, but cannot land inside this line.
    std::fflush(stdout);
    for (std::size_t n = 0; n < SHOT_LINES_PER_STEP && g_outgoing.next < text.size(); ++n) {
        line = "mh4g-shotdata " + std::to_string(g_outgoing.id) + ' ';
        line.append(text, g_outgoing.next, SHOT_LINE);
        line += '\n';
        const char* p = line.data();
        std::size_t left = line.size();
        while (left > 0) {
            const ssize_t sent = ::write(STDOUT_FILENO, p, left);
            if (sent <= 0) {
                break;
            }
            p += sent;
            left -= static_cast<std::size_t>(sent);
        }
        g_outgoing.next += SHOT_LINE;
    }
    if (g_outgoing.next >= text.size()) {
        std::printf("mh4g-shotend %u\n", g_outgoing.id);
        g_outgoing.active = false;
        g_outgoing.text = std::string{};
    }
    std::fflush(stdout);
}

/// --shots: on the emulation thread, after StepAb. When the current --ab state reaches the next
/// of g_shot_at, asks the renderer for a capture, which it draws at its next SwapBuffers. A
/// capture that cannot start then (the previous one in progress, too many waiting) is skipped.
void StepShots(Core::System& system) {
    if (g_shot_at.empty() || !g_ab_started || g_shot_next >= g_shot_at.size() ||
        std::chrono::steady_clock::now() - g_ab_since <
            std::chrono::seconds(g_shot_at[g_shot_next])) {
        return;
    }
    const int at = g_shot_at[g_shot_next++];
    VideoCore::RendererBase& renderer = system.GPU().Renderer();
    std::size_t waiting = 0;
    {
        std::scoped_lock lock{Shots().mutex};
        waiting = Shots().shots.size();
    }
    if (g_shot_busy.load(std::memory_order_acquire) || renderer.IsScreenshotPending() ||
        waiting >= SHOTS_WAITING) {
        std::printf("mh4g-shot: skipped ab=%d at=%d (%s)\n", g_ab_state, at,
                    waiting >= SHOTS_WAITING ? "captures waiting to be sent"
                                             : "the previous capture is in progress");
        std::fflush(stdout);
        return;
    }
    const u32 scale = std::max(1u, renderer.GetResolutionScaleFactor());
    const u32 top_w = Core::kScreenTopWidth * scale;
    const u32 top_h = Core::kScreenTopHeight * scale;
    const u32 bottom_w = Core::kScreenBottomWidth * scale;
    const u32 bottom_h = Core::kScreenBottomHeight * scale;
    Shot shot{++g_shot_id, g_ab_state, MulNow(), scale, at, top_w, top_h + bottom_h, nullptr};
    constexpr std::size_t PAGE = 0x1000;
    const std::size_t bytes = (std::size_t{shot.width} * shot.height * 4 + PAGE - 1) & ~(PAGE - 1);
    shot.pixels = static_cast<u8*>(memalign(PAGE, bytes));
    if (shot.pixels == nullptr) {
        std::printf("mh4g-shot: no memory for a %ux%u capture\n", shot.width, shot.height);
        std::fflush(stdout);
        return;
    }
    std::printf("mh4g-shot %u: requested ab=%d at=%d %ux%u%s\n", shot.id, shot.state, at,
                shot.width, shot.height,
                g_shot_test == 1 ? " (render only)" : g_shot_test == 2 ? " (send only)" : "");
    std::fflush(stdout);
    if (g_shot_test == 2) {
        // Synthetic pixels in the renderer's BGRA: a gradient with the capture's number in it.
        for (u32 y = 0; y < shot.height; ++y) {
            for (u32 x = 0; x < shot.width; ++x) {
                u8* p = shot.pixels + (std::size_t{y} * shot.width + x) * 4;
                p[0] = static_cast<u8>(x);
                p[1] = static_cast<u8>(y);
                p[2] = static_cast<u8>(shot.id * 40);
                p[3] = 255;
            }
        }
        std::scoped_lock lock{Shots().mutex};
        Shots().shots.push_back(shot);
        return;
    }
    Layout::FramebufferLayout layout{};
    layout.width = shot.width;
    layout.height = shot.height;
    layout.top_screen_enabled = true;
    layout.bottom_screen_enabled = true;
    layout.top_screen = {0, 0, top_w, top_h};
    layout.bottom_screen = {(top_w - bottom_w) / 2, top_h, (top_w + bottom_w) / 2, top_h + bottom_h};
    layout.render_3d_mode = Settings::StereoRenderOption::Off;
    g_shot_busy.store(true, std::memory_order_release);
    renderer.RequestScreenshot(
        shot.pixels,
        [shot](bool) {
            if (g_shot_test == 1) {
                std::printf("mh4g-shot %u: rendered, dropped\n", shot.id);
                std::fflush(stdout);
                std::free(shot.pixels);
                g_shot_busy.store(false, std::memory_order_release);
                return;
            }
            {
                std::scoped_lock lock{Shots().mutex};
                Shots().shots.push_back(shot);
            }
            g_shot_busy.store(false, std::memory_order_release);
        },
        layout);
}

/// S3-05: whether the game at `path` is the one the recompiled code is for, with the very code it
/// was recompiled from. The code Azahar's loader puts in memory is the installed update's when
/// there is one, else the game's own, with the code mods of the mods folder applied; any other
/// code would run in the interpreter, far too slowly. The same checks as upstream's frontend
/// (PrepareBackendFor and CodeToBeLoaded in port/src/frontend.cpp). `why` says what failed.
bool IsRecompiledGame(const std::string& path, std::string& why) {
    u64 program_id = 0;
    const auto loader = Loader::GetLoader(path);
    if (!loader || loader->ReadProgramId(program_id) != Loader::ResultStatus::Success ||
        program_id == 0) {
        why = "the game's program id can't be read";
        return false;
    }
    std::string error;
    if (!Port::ARM_Recomp::InitStaticCode(error)) {
        why = error;
        return false;
    }
    const u64 code_title = Port::ARM_Recomp::CodeTitleId();
    if (code_title != 0 && code_title != program_id) {
        char text[96];
        std::snprintf(text, sizeof(text), "the recompiled code is for %016llx, not %016llx",
                      static_cast<unsigned long long>(code_title),
                      static_cast<unsigned long long>(program_id));
        why = text;
        return false;
    }
    constexpr u64 UPDATE_TID_HIGH = 0x0004000e00000000;
    FileSys::NCCHContainer update(Service::AM::GetTitleContentPath(
        Service::FS::MediaType::SDMC, (program_id & 0xFFFFFFFF) | UPDATE_TID_HIGH));
    FileSys::NCCHContainer base(path);
    FileSys::NCCHContainer* ncch =
        update.Load() == Loader::ResultStatus::Success ? &update : &base;
    std::vector<u8> code;
    if (ncch->Load() != Loader::ResultStatus::Success ||
        ncch->LoadSectionExeFS(".code", code) != Loader::ResultStatus::Success) {
        why = "the game's code can't be read";
        return false;
    }
    const auto patched = ncch->ApplyCodePatch(code);
    if (patched != Loader::ResultStatus::Success && patched != Loader::ResultStatus::ErrorNotUsed) {
        why = "the code mods can't be applied";
        return false;
    }
    if (!Port::ARM_Recomp::IsRecompiledCode(code)) {
        why = "the game's code isn't the recompiled one (its update missing, or a code mod)";
        return false;
    }
    return true;
}

/// S3-05: the production defaults, for the recompiled game launched without options. What the
/// console sessions ran with since E52 (`--cpu recomp --async-shaders --fps-cap 29.92 --cpu-clock
/// 100`), plus --perf every 10 s into a file on the SD card, where nothing reads stdout.
void ApplyProductionDefaults() {
    g_production = true;
    g_cpu = Cpu::Recomp;
    g_async_shaders = true;
    g_fps_cap = AB_CAP; // two VBlanks of the emulated LCD a frame
    g_cpu_clock = 100;
    g_want_hooks = true;
    g_perf = true;
    g_perf_period = 10;
    // Launched by nxlink (with only the game's path), the reports keep going to the PC.
    static bool log_open = false;
    if (!log_open && !Platform::LaunchedByNxlink() &&
        std::freopen(kProductionLog, "w", stdout) != nullptr) {
        std::setvbuf(stdout, nullptr, _IOFBF, 16384);
        log_open = true;
    }
}

/// S3-05: back to Dekopon's own behaviour, for a game other than the recompiled one loaded after
/// it from Dekopon's menu (the log file stays open).
void ClearProductionDefaults() {
    if (!g_production) {
        return;
    }
    g_production = false;
    g_cpu = Cpu::Default;
    g_async_shaders = false;
    g_fps_cap = 0;
    g_cpu_clock = 0;
    g_want_hooks = false;
    g_perf = false;
    g_perf_period = 1;
}

} // namespace

SvcProbe BeforeSvc(u32 imm, u32 r0) {
    if (!g_perf) {
        return {};
    }
    constexpr u32 SVC_SEND_SYNC_REQUEST = 0x32;
    u32 cmdbuf = 0;
    if (imm == SVC_SEND_SYNC_REQUEST) {
        const Kernel::Thread* thread =
            Core::System::GetInstance().Kernel().GetCurrentThreadManager().GetCurrentThread();
        cmdbuf = thread ? static_cast<u32>(thread->GetCommandBufferAddress()) : 0;
    }
    return {NowNs(), imm, r0, cmdbuf};
}

void AfterSvc(const SvcProbe& probe) {
    if (probe.start_ns == 0) {
        return;
    }
    const u64 took = NowNs() - probe.start_ns;
    if (took < SLOW_SVC_NS) {
        return;
    }
    if (g_slow_count == g_slow_svcs.size()) {
        ++g_slow_dropped;
        return;
    }
    SlowSvc& slow = g_slow_svcs[g_slow_count++];
    slow = {probe.imm, static_cast<u32>(took / 1000), 0, 0, "-"};
    if (probe.cmdbuf == 0) {
        return;
    }
    // The reply is in the caller's command buffer now; the handle still names its session.
    Core::System& system = Core::System::GetInstance();
    const auto process = system.Kernel().GetCurrentProcess();
    const auto session =
        process ? process->handle_table.Get<Kernel::ClientSession>(probe.handle) : nullptr;
    if (session) {
        std::snprintf(slow.name, sizeof(slow.name), "%s", session->GetName().c_str());
    }
    slow.header = system.Memory().Read32(probe.cmdbuf);
    slow.word2 = system.Memory().Read32(probe.cmdbuf + 8);
}

void ParseArgs(int argc, char* argv[]) {
    g_any_option = argc > 2; // S3-05: argv[1] is the game's path
    for (int i = 2; i < argc; ++i) {
        if (std::strcmp(argv[i], "--cpu") == 0 && i + 1 < argc) {
            const char* name = argv[++i];
            if (std::strcmp(name, "recomp") == 0) {
                g_cpu = Cpu::Recomp;
            } else if (std::strcmp(name, "jit") == 0) {
                g_cpu = Cpu::Jit;
            }
        } else if (std::strcmp(argv[i], "--trace") == 0) {
            g_trace = true;
        } else if (std::strcmp(argv[i], "--exit") == 0) {
            g_exit = true;
        } else if (std::strcmp(argv[i], "--perf") == 0) {
            g_perf = true;
        } else if (std::strcmp(argv[i], "--async-gpu") == 0) {
            g_sync_gpu = false;
        } else if (std::strcmp(argv[i], "--sync-gpu") == 0) {
            g_sync_gpu = true;
        } else if (std::strcmp(argv[i], "--async-shaders") == 0) {
            g_async_shaders = true;
        } else if (std::strcmp(argv[i], "--fastmem") == 0) {
            g_fastmem = Fastmem::On;
        } else if (std::strcmp(argv[i], "--no-fastmem") == 0) {
            g_fastmem = Fastmem::Off;
        } else if (std::strcmp(argv[i], "--no-vsync") == 0) {
            g_no_vsync = true;
        } else if (std::strcmp(argv[i], "--fps-cap") == 0 && i + 1 < argc) {
            g_fps_cap = std::max(0.0f, std::strtof(argv[++i], nullptr));
            g_want_hooks = true;
        } else if (std::strcmp(argv[i], "--no-filters") == 0) {
            g_no_filters = true;
            g_want_hooks = true;
        } else if (std::strcmp(argv[i], "--ab") == 0 && i + 1 < argc) {
            g_ab_seconds = std::max(0, std::atoi(argv[++i]));
            g_want_hooks = g_want_hooks || g_ab_seconds > 0;
        } else if (std::strcmp(argv[i], "--ab-res") == 0 && i + 1 < argc) {
            g_ab_res = 0;
            for (const char* p = argv[++i]; *p != '\0';) {
                char* end = nullptr;
                const long res = std::strtol(p, &end, 10);
                if (end == p) {
                    break;
                }
                if (res > 0 && res < 32) {
                    g_ab_res |= 1u << res;
                }
                p = *end == ',' ? end + 1 : end;
            }
        } else if (std::strcmp(argv[i], "--cpu-clock") == 0 && i + 1 < argc) {
            g_cpu_clock = std::clamp(std::atoi(argv[++i]), 0, 400);
        } else if (std::strcmp(argv[i], "--gpu-clock") == 0 && i + 1 < argc) {
            g_gpu_mhz = std::clamp(std::atoi(argv[++i]), 0, kGpuMaxMhz);
        } else if (std::strcmp(argv[i], "--dekopon-gs") == 0) {
            g_dekopon_gs = true;
        } else if (std::strcmp(argv[i], "--no-gs") == 0) {
            g_no_gs = true;
        } else if (std::strcmp(argv[i], "--bottom-1x") == 0) {
            g_bottom_1x = true;
            g_bottom_min = 2;
        } else if (std::strcmp(argv[i], "--bottom-1x-from") == 0 && i + 1 < argc) {
            g_bottom_1x = true;
            g_bottom_min = static_cast<u32>(std::clamp(std::atoi(argv[++i]), 2, 10));
        } else if (std::strcmp(argv[i], "--no-bottom-1x") == 0) {
            g_bottom_1x = false;
        } else if (std::strcmp(argv[i], "--no-feedback-loop") == 0) {
            g_feedback_loop = false;
        } else if (std::strcmp(argv[i], "--mul") == 0 && i + 1 < argc) {
            const char* name = argv[++i];
            g_mul = std::strcmp(name, "plain") == 0  ? 0
                    : std::strcmp(name, "rule") == 0 ? 1
                    : std::strcmp(name, "zero") == 0 ? 2
                                                     : -1;
            if (g_mul < 0) {
                std::printf("mh4g: --mul '%s' is not plain, rule or zero; keeping the setting\n",
                            name);
            }
        } else if (std::strcmp(argv[i], "--shots") == 0 && i + 1 < argc) {
            g_shot_at.clear();
            const char* p = argv[++i];
            while (*p != '\0') {
                char* end = nullptr;
                const long at = std::strtol(p, &end, 10);
                if (end == p || at < 0 || (*end != ',' && *end != '\0')) {
                    g_shot_at.clear();
                    std::printf("mh4g: --shots '%s' is not a list of seconds such as 2,20; "
                                "no captures\n", argv[i]);
                    break;
                }
                g_shot_at.push_back(static_cast<int>(at));
                p = *end == ',' ? end + 1 : end;
            }
            std::sort(g_shot_at.begin(), g_shot_at.end());
        } else if (std::strcmp(argv[i], "--shots-test") == 0 && i + 1 < argc) {
            const char* name = argv[++i];
            g_shot_test = std::strcmp(name, "render") == 0 ? 1 : std::strcmp(name, "send") == 0 ? 2 : 0;
        } else if (std::strcmp(argv[i], "--ab-states") == 0 && i + 1 < argc) {
            if (!ParseAbStates(argv[++i])) {
                std::printf("mh4g: --ab-states '%s' is not clk/cap/filters[/gs[/mul[/ko[/b1[/gpu[/fl]]]]]][,...];"
                            "keeping the four default states\n", argv[i]);
            }
        }
    }
}

void AfterRunLoop(Core::System& system) {
    // VideoCore::GPU reads the setting only in its constructor, inside System::Load.
    if (g_restore_async_gpu) {
        Settings::values.async_gpu_emulation = g_saved_async_gpu;
        if (g_async_shaders) {
            Settings::values.async_shader_compilation = g_saved_async_shaders;
        }
        if (g_set_fastmem) {
            Settings::values.fastmem = g_saved_fastmem;
            PrintArena(system, true);
        }
        if (g_cpu_clock > 0) {
            // S3-12: the run's CPU Clock, on the timers only; the user's setting stays as it is.
            system.CoreTiming().UpdateClockSpeed(static_cast<u32>(g_cpu_clock));
            std::printf("mh4g: CPU Clock %d%% for this run\n", g_cpu_clock);
            std::fflush(stdout);
        }
        // S5-01 (E79): the Switch's clocks, after the load and its CPU boost.
        if (!g_clock_open) {
            g_clock_open = Clock::Open();
            if (!g_clock_open) {
                std::printf("mh4g-clk: clkrst unavailable (0x%x)\n", Clock::LastError());
            } else {
                std::uint32_t rates[32];
                const int n = Clock::GpuRates(rates, 32);
                std::printf("mh4g-clk: now cpu=%u gpu=%u mem=%u MHz; the GPU's rates:",
                            Mhz(Clock::Rate(Clock::Module::Cpu)),
                            Mhz(Clock::Rate(Clock::Module::Gpu)),
                            Mhz(Clock::Rate(Clock::Module::Mem)));
                for (int k = 0; k < n; ++k) {
                    std::printf(" %.1f", rates[k] / 1e6);
                }
                if (n > 0) {
                    std::printf("\n");
                } else {
                    std::printf(" unknown (0x%x)\n", Clock::LastError());
                }
            }
        }
        if (g_gpu_mhz > 0) {
            ApplyGpu(g_gpu_mhz);
            std::printf("mh4g-clk: GPU %d MHz for this run, %u MHz read\n", g_gpu_mhz,
                        Mhz(Clock::Rate(Clock::Module::Gpu)));
        }
        std::fflush(stdout);
        g_restore_async_gpu = false;
    }
    StepAb(system);
    StepClock();
    StepShots(system);
    StepSend();
    if (!g_perf) {
        return;
    }
#ifdef MH4G_RC_STATS
    if (g_cpu == Cpu::Recomp) {
        PrintStats(system);
    }
#endif
    const auto now = std::chrono::steady_clock::now();
    if (now - g_last_perf < std::chrono::seconds(g_perf_period)) {
        return;
    }
    g_last_perf = now;
    const Core::PerfStats::Results r = system.GetLastPerfStats();
    if (r.system_fps <= 0.0) {
        return; // No 30-VBlank window has closed yet: the numbers are not meaningful (E22).
    }
    const Heap heap = ReadHeap();
    constexpr double ms = 1000.0;
    // clk: Dekopon's "CPU Clock" (S3-02c). Its menu entry applies it to the timers at once, so
    // the setting is the clock in force, except while Dekopon's experimental movie throttle runs
    // or --ab sets the timers itself (then clk is --ab's). S3-06: cap is the game's frame cap
    // (0: its own), fxd/fxs the heavy post-processing passes drawn/skipped, ab the --ab state.
    const Hooks::FilterCounts fx = Hooks::TakeFilterCounts();
    const int clock = g_ab_started ? g_ab_clock : BaseClock();
    std::printf("perf speed=%.0f%% vblank_fps=%.1f game_fps=%.1f vblank_ms=%.2f svc_ms=%.2f "
                "ipc_ms=%.2f gpu_ms=%.2f swap_ms=%.2f rest_ms=%.2f cpu_ms=%.2f other_ms=%.2f "
                "heap_mib=%zu res=%u clk=%d cap=%.1f fxd=%u fxs=%u ab=%d gs=%d mul=%d ko=%u b1=%d "
                "cpu_mhz=%u gpu_mhz=%u mem_mhz=%u gpu_fixes=%u fl=%d\n",
                r.emulation_speed * 100.0, r.system_fps, r.game_fps, r.time_vblank_interval * ms,
                r.time_hle_svc * ms, r.time_hle_ipc * ms, r.time_gpu * ms, r.time_swap * ms,
                r.time_remaining * ms, r.time_cpu * ms, (r.time_remaining - r.time_cpu) * ms,
                heap.in_use, Settings::values.resolution_factor.GetValue(), clock,
                static_cast<double>(Hooks::FrameCap()), fx.drawn, fx.skipped,
                g_ab_started ? g_ab_state : -1,
                GsNow(), MulNow(), VideoCore::mh4g_fs_knockout.load(std::memory_order_relaxed),
                BottomField(), Mhz(Clock::Rate(Clock::Module::Cpu)),
                Mhz(Clock::Rate(Clock::Module::Gpu)), Mhz(Clock::Rate(Clock::Module::Mem)),
                g_gpu_reapplied, FeedbackNow() ? 1 : 0);
    PrintFrameTimes();
    PrintLoad();
    std::fflush(stdout);
    // The game maps memory after the first slice: say again how much the arena mirrors when it
    // changes, looking every ~10 s because counting reads the whole 1 MiB map.
    if (g_set_fastmem && ++g_arena_check % 10 == 0) {
        PrintArena(system, false);
    }
}

bool GuestExited() {
    return g_guest_exited;
}

bool ExitAfterGuest() {
    return g_exit && g_guest_exited;
}

void BeforeLoad(Core::System& system, const std::string& path) {
    // A game loaded after another one from Dekopon's menu starts with Dynarmic again, as upstream's
    // frontend does; the recompiled cores come back below only for the recompiled game.
    system.SetCPUFactory(nullptr);
    // S3-05: without options, the production defaults for the recompiled game, decided at every
    // load; Dekopon's own behaviour for any other.
    if (!g_any_option) {
        std::string why;
        if (IsRecompiledGame(path, why)) {
            ApplyProductionDefaults();
            std::printf("mh4g: production defaults for the recompiled game (log every %d s)\n",
                        g_perf_period);
        } else {
            ClearProductionDefaults();
            std::printf("mh4g: Dekopon's own CPU: %s\n", why.c_str());
        }
        std::fflush(stdout);
    }
    if (g_cpu == Cpu::Default && !g_trace && !g_exit && !g_perf && !g_sync_gpu && !g_no_vsync &&
        !g_async_shaders && g_fastmem == Fastmem::Default) {
        return;
    }
    if (g_no_vsync) {
#ifdef DEKOPON_PROFILING
        // Dekopon reads use_vsync every frame and saves it when a menu closes, so the swapchain
        // gets its own switch instead of a changed setting.
        VideoCore::mh4g_no_vsync.store(true, std::memory_order_relaxed);
        std::printf("mh4g: no-vsync on (S2-19 experiment)\n");
#else
        std::printf("mh4g: --no-vsync needs the profiler build (PROF=1); ignored\n");
#endif
    }
    g_saved_async_gpu = Settings::values.async_gpu_emulation.GetValue();
    Settings::values.async_gpu_emulation = !g_sync_gpu;
    if (g_async_shaders) {
        g_saved_async_shaders = Settings::values.async_shader_compilation.GetValue();
        Settings::values.async_shader_compilation = true;
    }
    g_set_fastmem = g_fastmem != Fastmem::Default || g_cpu == Cpu::Recomp;
    if (g_set_fastmem) {
        g_saved_fastmem = Settings::values.fastmem.GetValue();
        Settings::values.fastmem = g_fastmem != Fastmem::Off;
    }
    g_arena_pages = 0;
    g_arena_check = 0;
    g_frames_seen = VideoCore::GetGameFrames().count;
    g_last_frame_ns = 0;
    g_presents_seen = VideoCore::GetPresents().count.load(std::memory_order_acquire);
    g_last_present_ns = 0;
    g_slow_count = 0;
    g_slow_dropped = 0;
    for (std::size_t stat = 0; stat < static_cast<std::size_t>(VideoCore::LoadStat::Count); ++stat) {
        (void)VideoCore::TakeLoadStat(static_cast<VideoCore::LoadStat>(stat));
    }
    g_restore_async_gpu = true;
    Kernel::SetSVCObserver(ObserveSvc);
    g_have_start = false;
    g_guest_exited = false;
    const Heap heap = ReadHeap();
    std::printf("mh4g: heap total=%zu MiB, in use=%zu MiB before loading the game\n", heap.total,
                heap.in_use);
#ifdef DEKOPON_PROFILING
    // Where the NRO was loaded: tools/wait_report.py subtracts the ELF's address of ParseArgs from
    // this one to resolve the return addresses of the mh4g-wait lines (S2-17).
    std::printf("mh4g: anchor ParseArgs=%llx\n",
                static_cast<unsigned long long>(reinterpret_cast<std::uintptr_t>(&ParseArgs)));
#endif
    // The graphics settings the run uses (Dekopon's presets change them, S2-15).
    const auto& s = Settings::values;
    std::printf("mh4g: graphics api=%d res=%u hw_shader=%d async_gpu=%d async_shaders=%d "
                "accurate_mul=%d right_eye_off=%d filter=%d vsync=%d fastmem=%d skip_slow_draw=%d "
                "skip_texture_copy=%d skip_cpu_write=%d render_delay_us=%u\n",
                static_cast<int>(Settings::GetWorkingGraphicsAPI()), s.resolution_factor.GetValue(),
                s.use_hw_shader.GetValue(), s.async_gpu_emulation.GetValue(),
                s.async_shader_compilation.GetValue(), s.shaders_accurate_mul.GetValue(),
                s.disable_right_eye_render.GetValue(), static_cast<int>(s.texture_filter.GetValue()),
                s.use_vsync.GetValue(), s.fastmem.GetValue(), s.skip_slow_draw.GetValue(),
                s.skip_texture_copy.GetValue(), s.skip_cpu_write.GetValue(),
                static_cast<unsigned>(s.delay_game_render_thread_us.GetValue()));
    if (g_cpu != Cpu::Recomp) {
        std::printf("mh4g: cpu=jit (Dekopon's Dynarmic)\n");
        std::fflush(stdout);
        return;
    }
    std::string error;
    if (!Port::ARM_Recomp::InitStaticCode(error)) {
        std::printf("mh4g: %s; keeping Dynarmic\n", error.c_str());
        std::fflush(stdout);
        return;
    }
    g_hooks_on = false;
    g_ab_started = false;
    // S3-12, S4-02: before the GPU builds its first shaders.
    VideoCore::mh4g_gs.store(BaseGs(), std::memory_order_relaxed);
    if (BaseGs() != VideoCore::GsVectors) {
        std::printf("mh4g: per-fragment lighting with the quaternion %s for this run\n",
                    BaseGs() == 1 ? "and Dekopon's geometry shader" : "unaligned");
    }
    VideoCore::mh4g_mul.store(g_mul, std::memory_order_relaxed);
    if (g_mul >= 0) {
        std::printf("mh4g: vertex shader multiplication %s for this run\n", MulName(g_mul));
    }
    // S5-06: the bottom screen at scale 1, from 3x unless the run says otherwise.
    VideoCore::mh4g_bottom_1x.store(g_bottom_1x, std::memory_order_relaxed);
    VideoCore::mh4g_bottom_min_scale.store(g_bottom_min, std::memory_order_relaxed);
    if (g_bottom_1x) {
        std::printf("mh4g: the bottom screen at scale 1 from %ux for this run\n", g_bottom_min);
    } else {
        std::printf("mh4g: the bottom screen at the internal resolution for this run\n");
    }
    // S5-01g (E80): a draw that samples its own color target reads it in place unless the run says
    // otherwise (the renderer copies it when the driver lacks the feedback loop layout).
    VideoCore::mh4g_feedback_loop.store(g_feedback_loop, std::memory_order_relaxed);
    if (!g_feedback_loop) {
        std::printf("mh4g: draws that sample their own target copy it first for this run\n");
    }
    if (g_want_hooks) {
        for (const std::string& line : Hooks::Install()) {
            std::printf("mh4g: %s\n", line.c_str());
        }
        g_hooks_on = true;
        Hooks::SetFrameCap(g_fps_cap);
        Hooks::SetSkipFilters(g_no_filters);
        std::printf("mh4g: frame cap %.2f (0: the game's own), heavy filters %s, ab every %d s\n",
                    static_cast<double>(g_fps_cap), g_no_filters ? "skipped" : "drawn",
                    g_ab_seconds);
    }
    if (!g_shot_at.empty()) {
        std::string list;
        for (const int at : g_shot_at) {
            list += (list.empty() ? "" : ",") + std::to_string(at);
        }
        if (g_ab_seconds > 0) {
            std::printf("mh4g: captures of both screens %s s after each ab switch\n", list.c_str());
        } else {
            std::printf("mh4g: --shots %s needs --ab; no captures\n", list.c_str());
        }
    }
    system.SetCPUFactory([](Core::System& sys, Memory::MemorySystem& memory, u32 core_id,
                            std::shared_ptr<Core::Timing::Timer> timer)
                             -> std::shared_ptr<Core::ARM_Interface> {
        return std::make_shared<Port::ARM_Recomp>(sys, memory, core_id, std::move(timer));
    });
    std::printf("mh4g: cpu=recomp, %zu recompiled functions\n", Port::ARM_Recomp::FunctionCount());
    std::fflush(stdout);
}

} // namespace MH4G
