// MH4 Genesis S5-01 (E79): the Switch's CPU, GPU and memory clocks, read and set through libnx's
// clkrst service (firmware 8.0.0 and later). It is a file of its own because <switch.h> declares a
// global `Service` struct that clashes with Azahar's `Service` namespace.
#pragma once

#include <cstdint>

namespace MH4G::Clock {

enum class Module { Cpu, Gpu, Mem };

/// Opens a clkrst session per module, once. False if none could be opened (LastError() says why).
bool Open();

/// The module's clock now, in Hz; 0 if it cannot be read.
std::uint32_t Rate(Module module);

/// Asks for the module's clock in Hz; the service picks the nearest one it supports. False on failure.
bool SetRate(Module module, std::uint32_t hz);

/// Writes up to `max` of the GPU's possible clocks, in Hz, to `out`, and returns how many it wrote
/// (0 if they cannot be read).
int GpuRates(std::uint32_t* out, int max);

/// The last failed call's result code (0: none).
std::uint32_t LastError();

} // namespace MH4G::Clock

namespace MH4G::Platform {

/// S3-05: whether nxlink launched the NRO (libnx's __nxlink_host is set), so stdout reaches the
/// PC. Launched from hbmenu, nothing reads it.
bool LaunchedByNxlink();

} // namespace MH4G::Platform
