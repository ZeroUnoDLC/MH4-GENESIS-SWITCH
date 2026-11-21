#include "mh4g_runtime.h"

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

namespace MH4G {

namespace {

enum class Cpu { Default, Jit, Recomp };

Cpu g_cpu = Cpu::Default;
bool g_trace = false;
bool g_exit = false;
bool g_guest_exited = false;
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
        }
    }
}

bool GuestExited() {
    return g_guest_exited;
}

bool ExitAfterGuest() {
    return g_exit && g_guest_exited;
}

void BeforeLoad(Core::System& system) {
    if (g_cpu == Cpu::Default && !g_trace && !g_exit) {
        return;
    }
    Kernel::SetSVCObserver(ObserveSvc);
    g_have_start = false;
    g_guest_exited = false;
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
