// MH4 Genesis G06: the hooks Dekopon's frontend calls when it is built with MH4G_RUNTIME_DIR
// (runtime/dekopon/patches/0001-dekopon-mh4g-hooks.patch).
#pragma once

namespace Core {
class System;
}

namespace MH4G {

/// Reads the options that follow the program path (argv[1]): `--cpu recomp|jit`, `--trace`,
/// `--exit` (leave Dekopon once the guest process exits, so nxlink -s ends by itself), `--perf`
/// (print Azahar's performance statistics once a second), `--async-gpu` (Dekopon's async GPU
/// thread for this run, without changing the user's settings; S2-16), `--flush-no-wait` (the
/// S2-18 ceiling experiment of patches/0005: small CPU reads stop waiting for the async GPU
/// thread; profiler builds only, and wrong whenever the game reads what the GPU wrote),
/// `--no-vsync` (S2-19, profiler builds only: the swapchain behaves as if VSync were off) and
/// `--dup-flush` (S2-21, profiler builds only: a VBlank with no new frame is submitted without
/// waiting for the GPU).
void ParseArgs(int argc, char* argv[]);

/// Called by the emulation loop after every successful RunLoop. With `--async-gpu`, the first call
/// puts the user's async GPU setting back, since the GPU already exists. With `--perf`, prints at
/// most once a second of wall time the statistics Dekopon computes every 30 guest VBlanks:
/// emulation speed, VBlanks and GSP frames per second, where each VBlank interval went (S2-10), and
/// the MiB malloc has handed out (`heap_mib`). `rest_ms` splits into `cpu_ms`, the guest code in the
/// CPU cores without its SVCs, and `other_ms`, the rest of the emulation thread: timing events such
/// as audio, and the scheduler (S2-11). Nothing is printed until Dekopon has closed a 30-VBlank
/// window.
void AfterRunLoop(Core::System& system);

/// Whether the guest called svcExitProcess. Azahar's kernel keeps running afterwards, so the
/// emulation loop asks after every RunLoop (S2-07).
bool GuestExited();

/// Whether to leave Dekopon now: `--exit` was given and the guest has exited.
bool ExitAfterGuest();

/// Called before System::Load. With `--cpu recomp`, registers the statically linked recompiled
/// code and makes the system create upstream's ARM_Recomp cores instead of Dynarmic. With any
/// option, prints the heap hbloader left after loading the NRO and installs a system call observer
/// that prints the guest's debug output, plus one line per system call with `--trace`, to stdout
/// (which nxlink -s forwards to the PC).
void BeforeLoad(Core::System& system);

} // namespace MH4G
