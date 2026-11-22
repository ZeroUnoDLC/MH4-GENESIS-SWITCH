#include "mh4g_runtime.h"

#include <malloc.h>

#include <chrono>
#include <cstddef>
#include <cstdio>
#include <cstring>
#include <memory>
#include <string>

#include "arm_recomp.h"
#include "core/arm/arm_interface.h"
#include "core/core.h"
#include "core/core_timing.h"
#include "core/hle/kernel/kernel.h"
#include "core/hle/kernel/process.h"
#include "core/hle/kernel/svc.h"
#include "core/hle/kernel/thread.h"
#include "core/memory.h"
#include "core/perf_stats.h"

#ifdef MH4G_RC_STATS
#include <algorithm>
#include <array>
#include <iterator>
#include <unordered_map>
#include <vector>

// Diagnostic code library: upstream's RC_CALL_COUNTS and patches/0003-recomp-runtime-stats.patch.
extern "C" u32 rc_call_counts(u32* out, u32 max);
extern "C" u32 rc_stat_counts(u64* out, u32 max);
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
constexpr const char* STAT_NAMES[] = {"mem",    "slow_read", "slow_write", "icall",
                                      "ic_miss", "lookup",   "budget",     "svc"};
constexpr u32 STAT_COUNT = static_cast<u32>(std::size(STAT_NAMES));
constexpr auto STATS_INTERVAL = std::chrono::seconds(10);
constexpr std::size_t HOT_COUNT = 20;

struct StatsWindow {
    std::chrono::steady_clock::time_point wall{};
    s64 guest_us = -1; // -1: no baseline yet
    std::array<u64, STAT_COUNT> events{};
    std::unordered_map<u32, u32> calls; // guest function address -> calls so far
};
StatsWindow g_stats;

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
    g_stats.wall = wall;
    g_stats.guest_us = guest_us;
    g_stats.events = events;
    if (baseline || vblanks <= 0.0) {
        return;
    }
    if (stat_count != STAT_COUNT) {
        std::printf("stats: the code library has %u event counters, this runtime expects %u\n",
                    stat_count, STAT_COUNT);
    }
    std::printf("stats wall_s=%.1f vblanks=%.0f functions=%u calls/vb=%.0f", seconds, vblanks,
                functions, static_cast<double>(calls) / vblanks);
    for (u32 i = 0; i < STAT_COUNT; ++i) {
        std::printf(" %s/vb=%.0f", STAT_NAMES[i],
                    static_cast<double>(events[i] - previous[i]) / vblanks);
    }
    std::printf("\n");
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

} // namespace

void ParseArgs(int argc, char* argv[]) {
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
        }
    }
}

void AfterRunLoop(Core::System& system) {
    if (!g_perf) {
        return;
    }
#ifdef MH4G_RC_STATS
    if (g_cpu == Cpu::Recomp) {
        PrintStats(system);
    }
#endif
    const auto now = std::chrono::steady_clock::now();
    if (now - g_last_perf < std::chrono::seconds(1)) {
        return;
    }
    g_last_perf = now;
    const Core::PerfStats::Results r = system.GetLastPerfStats();
    if (r.system_fps <= 0.0) {
        return; // No 30-VBlank window has closed yet: the numbers are not meaningful (E22).
    }
    const Heap heap = ReadHeap();
    constexpr double ms = 1000.0;
    std::printf("perf speed=%.0f%% vblank_fps=%.1f game_fps=%.1f vblank_ms=%.2f svc_ms=%.2f "
                "ipc_ms=%.2f gpu_ms=%.2f swap_ms=%.2f rest_ms=%.2f cpu_ms=%.2f other_ms=%.2f "
                "heap_mib=%zu\n",
                r.emulation_speed * 100.0, r.system_fps, r.game_fps, r.time_vblank_interval * ms,
                r.time_hle_svc * ms, r.time_hle_ipc * ms, r.time_gpu * ms, r.time_swap * ms,
                r.time_remaining * ms, r.time_cpu * ms, (r.time_remaining - r.time_cpu) * ms,
                heap.in_use);
    std::fflush(stdout);
}

bool GuestExited() {
    return g_guest_exited;
}

bool ExitAfterGuest() {
    return g_exit && g_guest_exited;
}

void BeforeLoad(Core::System& system) {
    if (g_cpu == Cpu::Default && !g_trace && !g_exit && !g_perf) {
        return;
    }
    Kernel::SetSVCObserver(ObserveSvc);
    g_have_start = false;
    g_guest_exited = false;
    const Heap heap = ReadHeap();
    std::printf("mh4g: heap total=%zu MiB, in use=%zu MiB before loading the game\n", heap.total,
                heap.in_use);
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
    system.SetCPUFactory([](Core::System& sys, Memory::MemorySystem& memory, u32 core_id,
                            std::shared_ptr<Core::Timing::Timer> timer)
                             -> std::shared_ptr<Core::ARM_Interface> {
        return std::make_shared<Port::ARM_Recomp>(sys, memory, core_id, std::move(timer));
    });
    std::printf("mh4g: cpu=recomp, %zu recompiled functions\n", Port::ARM_Recomp::FunctionCount());
    std::fflush(stdout);
}

} // namespace MH4G
