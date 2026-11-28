#include "mh4g_clock.h"

#include <netinet/in.h> // struct in_addr, for libnx's __nxlink_host
#include <switch.h>

namespace MH4G::Clock {
namespace {

constexpr PcvModuleId kModuleIds[3] = {PcvModuleId_CpuBus, PcvModuleId_GPU, PcvModuleId_EMC};
ClkrstSession g_sessions[3];
bool g_have[3] = {};
bool g_tried = false;
bool g_open = false;
std::uint32_t g_last_error = 0;

int Index(Module module) {
    return module == Module::Cpu ? 0 : module == Module::Gpu ? 1 : 2;
}

bool Check(Result rc) {
    if (R_FAILED(rc)) {
        g_last_error = rc;
        return false;
    }
    return true;
}

} // namespace

bool Open() {
    if (g_tried) {
        return g_open;
    }
    g_tried = true;
    if (!hosversionAtLeast(8, 0, 0) || !Check(clkrstInitialize())) {
        return false;
    }
    for (int i = 0; i < 3; ++i) {
        // 3, as the official system modules open their sessions (libnx's clkrst.h).
        g_have[i] = Check(clkrstOpenSession(&g_sessions[i], kModuleIds[i], 3));
        g_open = g_open || g_have[i];
    }
    return g_open;
}

std::uint32_t Rate(Module module) {
    const int i = Index(module);
    u32 hz = 0;
    if (!g_have[i] || !Check(clkrstGetClockRate(&g_sessions[i], &hz))) {
        return 0;
    }
    return hz;
}

bool SetRate(Module module, std::uint32_t hz) {
    const int i = Index(module);
    return g_have[i] && Check(clkrstSetClockRate(&g_sessions[i], hz));
}

int GpuRates(std::uint32_t* out, int max) {
    if (!g_have[1] || max <= 0) {
        return 0;
    }
    PcvClockRatesListType type{};
    s32 count = 0;
    if (!Check(clkrstGetPossibleClockRates(&g_sessions[1], out, max, &type, &count))) {
        return 0;
    }
    return count < max ? count : max;
}

std::uint32_t LastError() {
    return g_last_error;
}

} // namespace MH4G::Clock

namespace MH4G::Platform {

bool LaunchedByNxlink() {
    return __nxlink_host.s_addr != 0;
}

} // namespace MH4G::Platform
