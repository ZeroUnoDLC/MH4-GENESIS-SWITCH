// MH4 Genesis G06: the hooks Dekopon's frontend calls when it is built with MH4G_RUNTIME_DIR
// (runtime/dekopon/patches/0001-dekopon-mh4g-hooks.patch).
#pragma once

#include <cstdint>
#include <string>

namespace Core {
class System;
}

namespace MH4G {

/// Reads the options that follow the program path (argv[1]): `--cpu recomp|jit`, `--trace`,
/// `--exit` (leave Dekopon once the guest process exits, so nxlink -s ends by itself), `--perf`
/// (print Azahar's performance statistics once a second), `--sync-gpu` (turn off Dekopon's async
/// GPU thread, which the hybrid uses by default since ADR-002; `--async-gpu` is still accepted),
/// `--async-shaders` (S2-24: Dekopon's async shader compilation for this run, without changing the
/// user's settings), `--fastmem` and `--no-fastmem` (Dekopon's fastmem arena on or off for this
/// run, the same way: S3-01 for any CPU; with `--cpu recomp` it is on unless `--no-fastmem`,
/// because the recompiled code reaches guest RAM through it since S3-02, ADR-003 M1; the first
/// AfterRunLoop prints whether the arena exists and how many pages it mirrors) and `--no-vsync`
/// (S2-19, profiler builds only: the swapchain behaves as if VSync were off).
/// The S2-18 and S2-21 experiments `--flush-no-wait` and `--dup-flush` became patches/0006.
/// S3-06, with `--cpu recomp` (mh4g_hooks.h): `--fps-cap N` sets the game's frame cap (frames per
/// second of emulated time; 0 or absent, the game's own 60), `--no-filters` skips the heavy
/// post-processing passes, and `--ab S` cycles every S seconds through four states for an A/B on
/// the console: the user's CPU Clock and the game's cap, or CPU Clock 100 % and a cap of two VBlanks
/// a frame, each with the heavy filters drawn and skipped. S3-10: `--ab-states LIST` replaces
/// those four with clk/cap/filters states separated by commas (clk 0: the user's CPU Clock; cap
/// 0: the game's own; filters 1 drawn, 0 skipped), e.g. `0/0/1,0/29.92/1,100/29.92/1`.
/// S3-12: a fourth field, gs 1 or 0, keeps or drops the quaternion geometry shader of per-fragment
/// lighting; `--no-gs` drops it for the whole run; `--cpu-clock N` sets the run's CPU Clock without
/// touching the user's setting; `--ab-res N` runs --ab only while the internal resolution is N, and
/// at any other one puts back the run's own settings (--cpu-clock, --fps-cap, filters, gs).
/// S4-03: gs 2 drops the geometry shader and passes the normal and the tangent instead of the
/// quaternion (VideoCore::mh4g_gs), the default since E59; -1 the run's own; `--dekopon-gs` puts
/// Dekopon's geometry shader back for the whole run; `--ab-res` takes a list, e.g. 2,3.
/// S4-02: `--mul plain|rule|zero` sets how the vertex shaders translated from the PICA multiply
/// (VideoCore::mh4g_mul; absent, the user's Accurate Multiplication setting, which means zero since
/// E56), and a fifth --ab-states field picks it per state: 0 plain, 1 the PICA's rule as Azahar
/// writes it, 2 zero, -1 the run's own.
/// S4-06: a sixth --ab-states field, ko, leaves parts of the fragment shaders out in profiler builds
/// (VideoCore::mh4g_fs_knockout: 1 the lighting's shadow, 2 its LUTs, 4 the fog, 8 the whole
/// lighting, 16 the procedural texture, 32 only the shadow map's reads, 64 the depth write, which
/// keeps early depth testing off: S5-01, E78; 128, the copy of a target a draw samples, measured
/// E80 and was then replaced by the fl field; S5-02, E83: 256 a fixed shadow map size instead of the
/// query in every fragment, 512 no byte rounding of each TEV stage's alpha (the colour's is left out
/// by default since E85); E86: 4096 rounds each stage's colour as before), to measure what each
/// costs.
/// The image is wrong on purpose.
/// S5-06: by default the bottom screen is drawn at scale 1 from 3x (VideoCore::mh4g_bottom_1x and
/// mh4g_bottom_min_scale): with the "Large top" layout the handheld shows it at 0.67x. E74 measured
/// ~17 points of speed gained at 3x and ~5% lost at 2x in the still village, where the GPU thread,
/// not the GPU, is the limit. `--no-bottom-1x` turns it off, `--bottom-1x-from N` applies it from
/// Nx, and `--bottom-1x` from 2x. A seventh --ab-states field, b1, picks it per state: 1 on (from
/// the run's lowest scale), 0 off, -1 the run's own. The perf line
/// says b1= (2: asked for, but off since its brake tripped), and `mh4g-b1` counts its draws, its
/// changes of surface and the surfaces its lookups made since the previous report. It applies only
/// to the main pass (viewport 240x320), not to the bordered passes, and a brake pauses it for 15
/// reports (b1=2) if its lookups make more than 150 surfaces between two reports, as the title
/// menu does.
/// S5-01 (E79): `--gpu-clock N` sets the Switch's GPU clock to N MHz for the run, through clkrst
/// (Dekopon only raises the CPU's while it loads; the GPU keeps the system's profile), at most 460,
/// sys-clk's cap in handheld mode; 0 or absent, the system's. An eighth --ab-states field, gpu,
/// picks it per state: N MHz, 0 the system's, -1 the run's own. The system's clock is read before
/// the first change and put back at exit; once a second a clock asked for is checked and set again
/// if the system changed it. The first report prints the CPU, GPU and memory clocks and the GPU's
/// possible rates (`mh4g-clk`), and the perf line ends with cpu_mhz=, gpu_mhz=, mem_mhz= (read
/// then) and gpu_fixes= (the times the clock had to be set again).
/// S5-01g (E80): a draw that samples its own color target (the game's colour correction) reads it
/// in place, in VK_EXT_attachment_feedback_loop_layout's layout, instead of Dekopon's copy of the
/// whole image, which ended the render pass (~2 ms a frame at 3x). `--no-feedback-loop` goes back to
/// the copy, and a ninth --ab-states field, fl, picks it per state: 1 in place, 0 the copy, -1 the
/// run's own. The perf line says fl=, and `mh4g-fb` counts the copies and the in-place draws (loops=).
/// Without the extension, or for a target with mipmaps, the renderer still copies.
/// `--shots LIST` (with --ab) captures both screens at the internal resolution LIST's seconds after
/// each --ab switch (e.g. 2,20) and prints them on stdout as `mh4g-shot` lines, zstd in base64,
/// which tools/mh4g_shots.py turns into PNGs and comparisons on the PC. `--shots-test render|send`
/// runs half of it, to tell a broken capture from a broken sender: the capture with its pixels
/// dropped, or synthetic pixels sent without a capture.
void ParseArgs(int argc, char* argv[]);

/// Called by the emulation loop after every successful RunLoop. The first call puts the user's
/// async GPU setting back, since the GPU already exists (ADR-002, step 2), and the other settings
/// the run changed (async shaders, fastmem). With `--perf`, prints at
/// most once a second of wall time the statistics Dekopon computes every 30 guest VBlanks:
/// emulation speed, VBlanks and GSP frames per second, where each VBlank interval went (S2-10), and
/// the MiB malloc has handed out (`heap_mib`). `rest_ms` splits into `cpu_ms`, the guest code in the
/// CPU cores without its SVCs, and `other_ms`, the rest of the emulation thread: timing events such
/// as audio, and the scheduler (S2-11). Nothing is printed until Dekopon has closed a 30-VBlank
/// window. Each perf line is followed by `mh4g-ft` (S3-03: the game frames since the previous
/// line), `mh4g-load` and `mh4g-pt` (S3-07: the rasterizer cache's uploads, downloads and new
/// surfaces, the emulation thread's waits for the GPU thread, and the gaps between presented
/// VBlanks), and one `mh4g-svc` line per slow system call (see BeforeSvc).
void AfterRunLoop(Core::System& system);

/// Whether the guest called svcExitProcess. Azahar's kernel keeps running afterwards, so the
/// emulation loop asks after every RunLoop (S2-07).
bool GuestExited();

/// Whether to leave Dekopon now: `--exit` was given and the guest has exited.
bool ExitAfterGuest();

/// Called before System::Load with the path of the game about to load. With `--cpu recomp`,
/// registers the statically linked recompiled code and makes the system create upstream's
/// ARM_Recomp cores instead of Dynarmic. With any option, prints the heap hbloader left after
/// loading the NRO and installs a system call observer that prints the guest's debug output, plus
/// one line per system call with `--trace`, to stdout (which nxlink -s forwards to the PC).
/// S3-05, production: launched without options (from hbmenu, or nxlink with only the game's path),
/// if the game is the one the recompiled code is for, with that same code (its installed update's,
/// and no code mod, as upstream's frontend checks), the production defaults apply: `--cpu recomp`,
/// the game's hooks, E52's pacing (CPU Clock 100 %, a cap of two VBlanks a frame), async shaders,
/// and `--perf` every 10 s into sdmc:/switch/dekopon/mh4g-perf.log instead of stdout. Any other
/// game keeps Dekopon's own behaviour.
void BeforeLoad(Core::System& system, const std::string& path);

/// S3-07: a system call in progress, from BeforeSvc to AfterSvc.
struct SvcProbe {
    std::uint64_t start_ns; // 0: not timed (no --perf)
    std::uint32_t imm;      // the SVC number
    std::uint32_t handle;   // r0 before the call: the session of svcSendSyncRequest
    std::uint32_t cmdbuf;   // the calling thread's IPC command buffer, for svcSendSyncRequest
};

/// S3-07: ARM_Recomp::Svc (patches/0002) calls these around the kernel's CallSVC, on the emulation
/// thread. With `--perf`, a call that keeps the host busy for 4 ms or more is kept for the next
/// report (`mh4g-svc`), with the service and command of an IPC request and its reply's third word.
/// Without `--perf` they do nothing.
SvcProbe BeforeSvc(std::uint32_t imm, std::uint32_t r0);
void AfterSvc(const SvcProbe& probe);

} // namespace MH4G
