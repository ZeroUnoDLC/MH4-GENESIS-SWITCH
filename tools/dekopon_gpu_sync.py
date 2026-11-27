#!/usr/bin/env python3
"""Generate runtime/dekopon/patches/0006-dekopon-gpu-sync.patch (ADR-002, S2-23).

The definitive changes to Dekopon's GPU synchronization that ADR-002 accepts. Unlike 0005 they do
not depend on the profiler, so every build of the hybrid applies them. They are added one step at
a time, each verified on the console:

- Step 1: RendererVulkan::SwapBuffers submits a VBlank that brought no new frame with
  Scheduler::Flush instead of Scheduler::Finish, as the presenting path does. Finish made the GPU
  thread wait for the whole GPU on every repeated VBlank (E33).
- Step 2 lives in runtime/dekopon/mh4g_runtime.cpp (the async GPU thread on by default).
- Step 3, coherence (C1 reinforced): a grow-only set of the guest physical memory the GPU wrote.
  RasterizerCache::InvalidateRegion adds every region it marks as GPU-owned (draws through
  FramebufferHelper, fills, texture copies and display transfers, all before their interrupt), and
  GPU::Execute adds the destination of every GSP fill and transfer before queueing it. With the
  async GPU thread busy, GPU::FlushRegion returns at once for a read that does not touch the set:
  the cache's dirty regions are part of it, so there is nothing to wait for or download. The read
  counts as the zone "GPU/Flush skipped".
- S2-24: with async shader compilation, draws of up to 6 vertices (fullscreen and lighting
  passes) still wait for their pipeline, as Azahar does off Switch. Dekopon skipped every draw on
  Switch, which left large parts of the screen dark for a moment in new areas (E43). Without async
  shader compilation every draw waits, as before.
- S3-03: GPU::SetBufferSwap notes the end of each game frame (NoteGameFrame, a ring of steady_clock
  times), so the hybrid can print frame intervals for level 7 of the plan. One clock read per
  game frame.
- S3-07: where zone loads spend their time. The rasterizer cache counts and times ValidateSurface,
  UploadSurface (with its wait for staging space and its DecodeTexture), DownloadSurface and
  CreateSurface; GPU::SyncGpuThread times the emulation thread waiting for the GPU thread; and
  RendererVulkan::SwapBuffers notes each presented VBlank in a ring (NotePresent), so the hybrid sees
  the screen stop. Relaxed atomics, two clock reads per timed call.
- S3-12: VideoCore::mh4g_gs 0 turns off the quaternion fix-up geometry shader of per-fragment
  lighting at run time: its vertex shaders and pipelines get keys of their own and are not written
  to the disk cache.
- S4-02: VideoCore::mh4g_mul picks how the vertex shaders translated from the PICA multiply: plain,
  the PICA's rule as Azahar writes it, or zero, the same rule written so that NAK makes each product
  one FMUL.DNZ. A mode other than the setting's gets keys of its own and stays out of the disk
  cache, as with mh4g_gs. Since E56 (35-39 % less GPU per frame at 1x, the same image) the
  decompiler writes zero, so Accurate Multiplication means zero. Changing the decompiler changes the
  shader cache version (GenerateSCMRev.cmake): Dekopon regenerates the cached vertex programs from
  their configs once. Azahar's rule, for --mul rule and --ab, is made in ShaderDiskCache from the
  zero GLSL.
- S4-03: VideoCore::mh4g_gs 2, the vectors, drops the quaternion geometry shader without changing
  the shading. The vertex shaders pass the normal and the tangent the normal quaternion turns the
  surface's z and x axes into, and the fragment shaders build their frame from them: q and -q are
  the same rotation, so there is no sign to align within a triangle. E58 showed that the geometry
  shader stage itself is what costs on Maxwell (a lean one with half the instructions cost the
  same). E59 measured the vectors with Dekopon's image and the savings of no geometry shader (the
  village at 2x from 31.8 to 28.0 ms of GPU a frame), and since then they are the default: the disk
  cache keeps their shaders, and Dekopon's geometry shader (1) and none (0) get keys of their own
  and stay out of it. The mode is read once when a shader is asked for and handed to the thread
  that generates it (Pica::Shader::mh4g_normal_vectors), so a switch never mixes a key with another
  mode's shader. The disk cache's loading makes the default's shaders when it regenerates them, and
  skips the pipelines an older cache kept with a geometry shader, whose vertex shader keys now mean
  the vectors.
- S5-06: VideoCore::mh4g_bottom_1x draws the bottom screen at scale 1 above 1x
  (docs/graphics/s5-06-pantalla-de-abajo-escala-1.md). The game draws it into the same target as
  the top screen (256x512 in the title menu), so RasterizerCache::GetFramebufferSurfaces tells its
  main pass by its 240x320 viewport, not by the target's size, which is what S4-01 got wrong
  (E70: requiring a 240-wide target left the village out too). Its draws ask for a surface the
  target's exact size at scale 1 (GetSurface), never GetSurfaceSubRect's fallback, which copies
  the params of a larger surface (E68); the display transfer blits it up to the top screen's
  scale. The bordered passes (248x328) are left out. LoadStat counts its draws, its switches and
  its surfaces for the load report, and a brake pauses it when it makes too many, as in the title
  menu, where each switch between its draws and others drops the surface and makes it again (E69).
  CopySurface and ValidateByReinterpretation do not scale those surfaces up while they are
  validated (E72), and InvalidateRegion keeps them registered between frames (E73). The mode
  applies from VideoCore::mh4g_bottom_min_scale, 3 by default: at 3x it gains ~17 points of speed,
  at 2x it costs ~5% in the still village, where the GPU thread is the limit (E74).
- S5-01: LoadStat counts Surface::CopyImageView, the whole-image copy a draw that samples its own
  target makes before it (a feedback loop), for the load report (mh4g-fb).
- S5-01 (E80, S5-01g): with VK_EXT_attachment_feedback_loop_layout, which NXVK has, a draw that
  samples its own color target reads it in place instead of through that copy, which ended the
  render pass and copied the whole image (~2 ms a frame at 3x in the village, E80). Instance
  enables the extension and its feature; the color formats' images get the feedback loop usage;
  every render pass declares a self-dependency, so they all stay compatible, and keeps its color
  attachment in the feedback loop layout when the format's images have that usage; every rasterizer
  pipeline gets the color feedback loop flag; SyncTextureUnits binds the target's own view in that
  layout, and Draw records a barrier inside the pass before the draw. GENERAL is not enough: the
  extension's proposal calls feedback loops in GENERAL against the specification.
  VideoCore::mh4g_feedback_loop turns it off, and a target with mipmaps still takes the copy.
  LoadStat counts those draws (mh4g-fb loops=).
- S5-02 (E83, E84): the SPIR-V fragment shaders round to the PICA's 8 bits (Byteround) by adding
  and subtracting 1.5 * 2^23, marked NoContraction, instead of OpRound. Mesa makes OpRound an
  fround_even, which NAK emits on Maxwell as an F2F in the conversion unit (a quarter of the FMA
  rate); the TEV rounds every stage's output, ~30 of them a fragment, ~6 ms a frame at 3x in the
  field (E83). The result is the same bit for bit (ties to even) while |v * 255| < 2^22.

Reads the pinned Dekopon files from git (HEAD of the tree given), applies anchored edits and
writes a unified diff relative to the tree's root. Every anchor must occur exactly once.
tools/dekopon_zones.py builds 0005 on top of these edits. None of the files is touched by 0001.

usage: dekopon_gpu_sync.py <dekopon tree> <output patch>
"""
import difflib
import subprocess
import sys

GPU_WRITTEN_DECL = '''// MH4 Genesis ADR-002: the guest physical memory the GPU has written (render targets, fills,
// texture copies and display transfers). The rasterizer cache and GSP's command handler add to it,
// and it only grows. GPU::FlushRegion skips waiting for the busy async GPU thread when a read does
// not touch it.
void NoteGpuWrite(PAddr addr, u32 size);
[[nodiscard]] bool GpuWrote(PAddr addr, u32 size);

struct GpuWrittenStats {
    std::size_t intervals;
    u64 bytes;
};
[[nodiscard]] GpuWrittenStats GetGpuWrittenStats();

// MH4 Genesis S3-03: when each game frame ended (the top screen's buffer swap), in steady_clock
// nanoseconds, for the hybrid's frame time report (level 7 of the plan). GPU::SetBufferSwap notes
// them on the emulation thread, which is also the one that reads them. The ring keeps the last 1024.
void NoteGameFrame();

struct GameFrames {
    u64 count;          // frames noted so far
    u64 end_ns[1024];   // the end of frame i is end_ns[i % 1024]
};
[[nodiscard]] const GameFrames& GetGameFrames();

// MH4 Genesis S3-07: where zone loads spend their time, for the hybrid's load report. The
// rasterizer cache adds on the thread that runs it (the GPU thread with the async GPU),
// GPU::SyncGpuThread on the emulation thread, and the hybrid takes the totals once per report.
enum class LoadStat : std::size_t {
    Validates,   // RasterizerCache::ValidateSurface: a texture or target brought up to date
    ValidateNs,
    Uploads,     // UploadSurface: guest memory decoded into a staging buffer and copied
    UploadNs,
    UploadBytes, //   the guest bytes they read
    StagingNs,   //   of UploadNs: finding staging space
    DecodeNs,    //   of UploadNs: DecodeTexture
    UploadMaxNs, //   the longest single upload
    Downloads,   // DownloadSurface: what the GPU drew, read back into guest memory
    DownloadNs,
    Creates,     // CreateSurface: a new or recycled surface
    CreateNs,
    Syncs,       // GPU::SyncGpuThread: the emulation thread waiting for the GPU thread to drain
    SyncNs,
    BottomDraws,    // S5-06: draws GetFramebufferSurfaces gave scale 1 as the bottom screen's
    BottomSwitches, // S5-06: changes between those and the other draws, each a change of surface
    BottomCreates,  // S5-06: surfaces CreateSurface made for those draws' lookups
    FeedbackCopies, // S5-01: Surface::CopyImageView, a draw sampling its own target (full copy)
    FeedbackPixels, //   the scaled pixels those copies moved
    FeedbackLoops,  // S5-01: such draws that read the target in place instead (no copy, E80)
    Count,
};
[[nodiscard]] u64 LoadNow(); // steady_clock nanoseconds
void AddLoadStat(LoadStat stat, u64 value);
void MaxLoadStat(LoadStat stat, u64 value);
[[nodiscard]] u64 TakeLoadStat(LoadStat stat); // its value, and it starts again from zero

// Counts one call to the stat it names and adds the call's time to the stat after it.
class LoadTimer {
public:
    explicit LoadTimer(LoadStat calls_) : calls{calls_}, start{LoadNow()} {}
    ~LoadTimer() {
        AddLoadStat(calls, 1);
        AddLoadStat(static_cast<LoadStat>(static_cast<std::size_t>(calls) + 1), LoadNow() - start);
    }
    LoadTimer(const LoadTimer&) = delete;
    LoadTimer& operator=(const LoadTimer&) = delete;

private:
    LoadStat calls;
    u64 start;
};

// MH4 Genesis S3-07: when the renderer presented each VBlank (RendererVulkan::SwapBuffers, on the
// GPU thread with the async GPU), so the hybrid sees the screen stop even when the emulation thread
// does not. The ring keeps the last 1024.
void NotePresent();

struct Presents {
    std::atomic<u64> count;                 // VBlanks presented so far
    std::array<std::atomic<u64>, 1024> at;  // presentation i happened at at[i % 1024]
};
[[nodiscard]] const Presents& GetPresents();

// MH4 Genesis S3-12, S4-03: what per-fragment lighting does with the normal quaternion, which the
// PICA interpolates with its sign aligned within each triangle. On GPUs with fragment barycentrics
// Dekopon aligns it in the fragment shader and the mode changes nothing.
//   2 the vectors, the default since E59: the vertex shader passes the normal and the tangent the
//     quaternion turns the surface's z and x axes into, and the fragment shader builds its frame
//     from them. q and -q are the same rotation, so there is no sign to align and no geometry
//     shader (E58: on Maxwell that stage itself costs ~4 ms a frame in the village at 2x).
//   1 Dekopon's: the quaternion, aligned by a geometry shader.
//   0 none: the quaternion without aligning it, which changes the shading of some models (E53).
// The hybrid sets it (--dekopon-gs, --no-gs, --ab). Shaders and pipelines made in a mode other
// than the default get keys of their own and stay out of the disk cache.
inline constexpr int GsVectors = 2;
inline std::atomic<int> mh4g_gs{GsVectors};

// MH4 Genesis S4-06: the parts of per-pixel work the profiler build's fragment shaders leave out,
// for its ablation A/B (--ab-states' sixth field): 1 the lighting's shadow term, 2 the lighting
// LUTs, 4 the fog, 8 the whole per-fragment lighting, 16 the procedural texture, 32 only the shadow
// map's reads (E64). The image is wrong on purpose, to see what each part costs; other builds never
// read it.
inline std::atomic<u32> mh4g_fs_knockout{0};

// MH4 Genesis S5-01 (E80): whether a draw that samples its own color target reads it in place, in
// the feedback loop layout of VK_EXT_attachment_feedback_loop_layout, instead of through
// Surface::CopyImageView's copy. The hybrid sets it (--no-feedback-loop, --ab-states' ninth
// field); without the extension the copy stays.
inline std::atomic<bool> mh4g_feedback_loop{true};

// MH4 Genesis S4-02: how the vertex shaders translated from the PICA multiply (MulMode): 0 plain
// (Accurate Multiplication off), 1 the PICA's rule as Azahar writes it (per component, the product,
// three NaN tests and three selections), 2 zero: the rule written as `min(|a|, |b|) == 0 ? 0 : a * b`,
// which NIR turns into fmulz and NAK into a single FMUL.DNZ. Zero differs from Azahar's rule only in
// 0 x NaN, which gives 0, and in the sign of a zero product. Since E56 the decompiler writes zero,
// so Accurate Multiplication on means zero. -1 follows the user's setting. The hybrid sets it
// (--mul, --ab). As with mh4g_gs, a mode other than the setting's gets keys of its own (MulSalt)
// and stays out of the disk cache, whose entries are always the setting's mode.
inline std::atomic<int> mh4g_mul{-1};

[[nodiscard]] inline u8 MulMode(bool accurate_mul) {
    const int mode = mh4g_mul.load(std::memory_order_relaxed);
    return static_cast<u8>(mode >= 0 && mode <= 2 ? mode : (accurate_mul ? 2 : 0));
}

[[nodiscard]] inline u64 MulSalt(u8 mode, bool accurate_mul) {
    return mode == (accurate_mul ? 2 : 0) ? 0 : 0xC2B2AE3D27D4EB4Full * (u64{mode} + 1);
}

// MH4 Genesis S5-06: the bottom screen at scale 1 while the internal resolution is above 1x. With
// the "Large top" layout the handheld shows it at 0.67x, so its pixels above 1x are never seen, and
// at 3x they cost ~8 ms a frame (E62). RasterizerCache::GetFramebufferSurfaces tells its draws by
// their viewport. The hybrid sets it (--bottom-1x, --ab). It changes no shader, so no cache key.
inline std::atomic<bool> mh4g_bottom_1x{false};

// S5-06 (E74): the lowest internal resolution the mode applies at. At 2x the still village is
// limited by the GPU thread, which the mode's two copies a frame load (~5% slower), while at 3x the
// GPU is the limit and the mode gains ~17 points of speed, so the hybrid applies it from 3x by
// default (--bottom-1x-from N changes it).
inline std::atomic<u32> mh4g_bottom_min_scale{3};

// S5-06's brake and diagnosis. In the first console run the cache made ~300 more surfaces than a
// plain 1x to 2x switch within a second, and the GPU ran out of memory. While the mode is on,
// CreateSurface calls NoteBottomCreate: it prints the first 24 surfaces the bottom screen's lookups
// make (mh4g_bottom_lookup), and if those lookups make more than 150 between two load reports it
// pauses the mode for 15 reports (mh4g_bottom_pause, which the hybrid counts down at each report)
// and says so. Other surfaces do not count: loading the game alone makes hundreds a second. The
// title menu trips it (E69: it alternates the bottom screen's draws with others on the same
// 256x512 target, so each switch drops the scale-1 surface and makes it again); a pause instead of
// an end lets the mode come back in the village.
inline std::atomic<u32> mh4g_bottom_pause{0};
inline thread_local bool mh4g_bottom_lookup = false;
// S5-06 diagnosis (E71: every bottom draw made a new surface, as if the exact lookup never found
// the previous one). mh4g_bottom_last is the slot index of the last surface those lookups returned;
// GetFramebufferSurfaces prints what the region holds on the first misses, and InvalidateRegion
// prints who removes that surface. Bounded by the two counters.
inline std::atomic<u32> mh4g_bottom_last{0xFFFFFFFFu};
// S5-06 (E72): while GetFramebufferSurfaces validates the bottom screen's scale-1 surfaces,
// CopySurface and ValidateByReinterpretation blit the top screen's content down to scale 1 instead
// of scaling the destination up to it, the cache's usual rule. The scale-up turned every new
// scale-1 surface into a 3x one, so the next exact lookup missed and made another: one per draw.
inline thread_local bool mh4g_bottom_validate = false;
// S5-06 (E73): the top screen's pass leaves the bottom screen's scale-1 surfaces fully invalid
// every frame, and InvalidateRegion dropped them, so the next frame made them again: ~1.2 ms a
// frame of the GPU thread at 2x. While the mode applies, it keeps them registered instead (their
// slot indices, as the bottom screen's lookups last returned them), and the next frame's lookup
// finds them and only validates its viewport.
inline std::atomic<u32> mh4g_bottom_color{0xFFFFFFFFu};
inline std::atomic<u32> mh4g_bottom_depth{0xFFFFFFFFu};
[[nodiscard]] inline bool Mh4gKeepBottom(u32 index) {
    return mh4g_bottom_1x.load(std::memory_order_relaxed) &&
           mh4g_bottom_pause.load(std::memory_order_relaxed) == 0 &&
           (index == mh4g_bottom_color.load(std::memory_order_relaxed) ||
            index == mh4g_bottom_depth.load(std::memory_order_relaxed));
}
inline std::atomic<u32> mh4g_bottom_misses{0};
inline std::atomic<u32> mh4g_bottom_drops{0};
void NoteBottomCreate(u32 addr, u32 width, u32 height, u32 stride, u32 res_scale, u32 format,
                      u32 type);

} // namespace VideoCore
'''

GS = "VideoCore::mh4g_gs.load(std::memory_order_relaxed)"

GPU_WRITTEN_IMPL = '''
// MH4 Genesis ADR-002: the memory the GPU has written, see NoteGpuWrite.
namespace {
std::mutex g_gpu_written_mutex;
boost::icl::interval_set<PAddr> g_gpu_written;
} // Anonymous namespace

void NoteGpuWrite(PAddr addr, u32 size) {
    if (size == 0) {
        return;
    }
    // Every draw notes its render targets, almost always the same ones (E38). The set only grows,
    // so a region this thread already noted is still in it: the repeats return without the lock.
    struct Noted {
        PAddr addr;
        u32 size;
    };
    thread_local std::array<Noted, 8> recent{};
    thread_local std::size_t next = 0;
    for (const Noted& noted : recent) {
        if (noted.addr == addr && noted.size == size) {
            return;
        }
    }
    const auto interval = boost::icl::interval<PAddr>::right_open(addr, addr + size);
    {
        std::scoped_lock lock{g_gpu_written_mutex};
        if (!boost::icl::contains(g_gpu_written, interval)) {
            g_gpu_written.add(interval);
        }
    }
    recent[next] = {addr, size};
    next = (next + 1) % recent.size();
}

bool GpuWrote(PAddr addr, u32 size) {
    if (size == 0) {
        return false;
    }
    const auto interval = boost::icl::interval<PAddr>::right_open(addr, addr + size);
    std::scoped_lock lock{g_gpu_written_mutex};
    return boost::icl::intersects(g_gpu_written, interval);
}

GpuWrittenStats GetGpuWrittenStats() {
    std::scoped_lock lock{g_gpu_written_mutex};
    return {g_gpu_written.iterative_size(), static_cast<u64>(boost::icl::length(g_gpu_written))};
}

// MH4 Genesis S3-03: the end of each game frame, see NoteGameFrame.
namespace {
GameFrames g_game_frames{};
} // Anonymous namespace

void NoteGameFrame() {
    const auto now = std::chrono::steady_clock::now().time_since_epoch();
    g_game_frames.end_ns[g_game_frames.count % std::size(g_game_frames.end_ns)] =
        static_cast<u64>(std::chrono::duration_cast<std::chrono::nanoseconds>(now).count());
    ++g_game_frames.count;
}

const GameFrames& GetGameFrames() {
    return g_game_frames;
}

// MH4 Genesis S3-07: the load report's totals and the presentation ring, see LoadStat.
namespace {
std::array<std::atomic<u64>, static_cast<std::size_t>(LoadStat::Count)> g_load_stats{};
Presents g_presents{};
} // Anonymous namespace

u64 LoadNow() {
    return static_cast<u64>(std::chrono::duration_cast<std::chrono::nanoseconds>(
                                std::chrono::steady_clock::now().time_since_epoch())
                                .count());
}

void AddLoadStat(LoadStat stat, u64 value) {
    g_load_stats[static_cast<std::size_t>(stat)].fetch_add(value, std::memory_order_relaxed);
}

void MaxLoadStat(LoadStat stat, u64 value) {
    auto& slot = g_load_stats[static_cast<std::size_t>(stat)];
    u64 seen = slot.load(std::memory_order_relaxed);
    while (seen < value && !slot.compare_exchange_weak(seen, value, std::memory_order_relaxed)) {
    }
}

u64 TakeLoadStat(LoadStat stat) {
    return g_load_stats[static_cast<std::size_t>(stat)].exchange(0, std::memory_order_relaxed);
}

// MH4 Genesis S5-06: see mh4g_bottom_pause. BottomCreates counts the bottom screen's lookups'
// surfaces since the last load report, so it is the window the brake looks at.
void NoteBottomCreate(u32 addr, u32 width, u32 height, u32 stride, u32 res_scale, u32 format,
                      u32 type) {
    static std::atomic<u32> printed{0};
    if (!mh4g_bottom_lookup) {
        return;
    }
    AddLoadStat(LoadStat::BottomCreates, 1);
    if (printed.fetch_add(1, std::memory_order_relaxed) < 24) {
        std::printf("mh4g-b1 create addr=%08x %ux%u stride=%u scale=%u format=%u type=%u\\n", addr,
                    width, height, stride, res_scale, format, type);
        std::fflush(stdout);
    }
    const u64 made = g_load_stats[static_cast<std::size_t>(LoadStat::BottomCreates)].load(
        std::memory_order_relaxed);
    if (made > 150 && mh4g_bottom_pause.exchange(15, std::memory_order_relaxed) == 0) {
        std::printf("mh4g: S5-06 paused for 15 reports: the bottom screen made %llu surfaces "
                    "since the last report\\n",
                    static_cast<unsigned long long>(made));
        std::fflush(stdout);
    }
}

void NotePresent() {
    const u64 count = g_presents.count.load(std::memory_order_relaxed);
    g_presents.at[count % g_presents.at.size()].store(LoadNow(), std::memory_order_relaxed);
    g_presents.count.store(count + 1, std::memory_order_release);
}

const Presents& GetPresents() {
    return g_presents;
}

'''

TRANSFER_SPAN = '''
namespace {

// MH4 Genesis ADR-002: the bytes a GSP transfer can write from its output address, published
// before it is queued. A texture copy writes its size plus the output gap after each line, as the
// software blitter does; a display transfer at most 4 bytes per output pixel.
u32 TransferOutputSpan(const Pica::DisplayTransferConfig& config) {
    if (config.is_texture_copy) {
        const u32 size = config.texture_copy.size & ~0xFu;
        const u32 gap = config.texture_copy.output_gap * 16;
        const u32 width = config.texture_copy.output_width * 16;
        if (gap == 0 || width == 0) {
            return size;
        }
        return (size + width - 1) / width * (width + gap);
    }
    return config.output_width * config.output_height * 4;
}

u32 FillSpan(u32 start, u32 end) {
    return end > start ? end - start : 0;
}

} // Anonymous namespace

'''

EDITS = {
    "src/video_core/gpu_thread.h": [
        ("} // namespace VideoCore\n", GPU_WRITTEN_DECL),
    ],
    "src/video_core/gpu_thread.cpp": [
        ('#include "video_core/gpu_thread.h"\n',
         '#include "video_core/gpu_thread.h"\n'
         '\n'
         '#include <chrono>\n'
         '#include <cstdio>\n'
         '#include <iterator>\n'
         '#include <mutex>\n'
         '#include <boost/icl/interval_set.hpp>\n'),
        ("void GPUThread::WaitIdle() {\n",
         GPU_WRITTEN_IMPL.lstrip("\n") + "void GPUThread::WaitIdle() {\n"),
    ],
    "src/video_core/rasterizer_cache/rasterizer_cache.h": [
        ('#include "video_core/custom_textures/custom_tex_manager.h"\n',
         '#include "video_core/custom_textures/custom_tex_manager.h"\n'
         '#include "video_core/gpu_thread.h"\n'
         '\n'
         '#include <cstdio>\n'),
        # S5-06 (E72): validate the bottom screen's scale-1 surfaces without scaling them up.
        ("    if (src_scale > dst_scale) {\n"
         "        dst_surface.ScaleUp(src_scale);\n"
         "    }\n",
         "    // MH4 Genesis S5-06 (E72): the bottom screen's scale-1 surfaces take a blit down instead.\n"
         "    if (src_scale > dst_scale && !VideoCore::mh4g_bottom_validate) {\n"
         "        dst_surface.ScaleUp(src_scale);\n"
         "    }\n"),
        ("        if (res_scale > surface.res_scale) {\n"
         "            surface.ScaleUp(res_scale);\n"
         "        }\n",
         "        // MH4 Genesis S5-06 (E72): not the bottom screen's scale-1 surfaces.\n"
         "        if (res_scale > surface.res_scale && !VideoCore::mh4g_bottom_validate) {\n"
         "            surface.ScaleUp(res_scale);\n"
         "        }\n"),
        ("        ValidateSurface(color_id, boost::icl::first(color_vp_interval),\n"
         "                        boost::icl::length(color_vp_interval));\n",
         "        VideoCore::mh4g_bottom_validate = mh4g_bottom; // MH4 Genesis S5-06 (E72)\n"
         "        ValidateSurface(color_id, boost::icl::first(color_vp_interval),\n"
         "                        boost::icl::length(color_vp_interval));\n"
         "        VideoCore::mh4g_bottom_validate = false;\n"),
        ("        ValidateSurface(depth_id, boost::icl::first(depth_vp_interval),\n"
         "                        boost::icl::length(depth_vp_interval));\n",
         "        VideoCore::mh4g_bottom_validate = mh4g_bottom; // MH4 Genesis S5-06 (E72)\n"
         "        ValidateSurface(depth_id, boost::icl::first(depth_vp_interval),\n"
         "                        boost::icl::length(depth_vp_interval));\n"
         "        VideoCore::mh4g_bottom_validate = false;\n"),
        # S5-06 (E73): keep the bottom screen's scale-1 surfaces registered when fully invalid.
        ("        surface.MarkInvalid(interval);\n"
         "        if (!surface.IsFullyInvalid()) {\n"
         "            return;\n"
         "        }\n"
         "        remove_surfaces.push_back(surface_id);\n",
         "        surface.MarkInvalid(interval);\n"
         "        if (!surface.IsFullyInvalid()) {\n"
         "            return;\n"
         "        }\n"
         "        if (VideoCore::Mh4gKeepBottom(surface_id.index)) { // MH4 Genesis S5-06 (E73)\n"
         "            return;\n"
         "        }\n"
         "        remove_surfaces.push_back(surface_id);\n"),
        # S5-06 diagnosis (E71): who removes the bottom screen's scale-1 surface.
        ("    for (const SurfaceId surface_id : remove_surfaces) {\n"
         "        UnregisterSurface(surface_id);\n"
         "    }\n",
         "    for (const SurfaceId surface_id : remove_surfaces) {\n"
         "        // MH4 Genesis S5-06 diagnosis (E71): who removes the bottom screen's surface.\n"
         "        if (surface_id.index == VideoCore::mh4g_bottom_last.load(std::memory_order_relaxed) &&\n"
         "            VideoCore::mh4g_bottom_drops.fetch_add(1, std::memory_order_relaxed) < 12) {\n"
         "            const Surface* owner = region_owner_id ? &slot_surfaces[region_owner_id] : nullptr;\n"
         "            std::printf(\"mh4g-b1 drop id=%u addr=%08x size=%u owner=%d owner_type=%d \"\n"
         "                        \"owner_scale=%d owner=%ux%u@%08x\\n\",\n"
         "                        surface_id.index, addr, size,\n"
         "                        owner ? static_cast<int>(region_owner_id.index) : -1,\n"
         "                        owner ? static_cast<int>(owner->type) : -1,\n"
         "                        owner ? static_cast<int>(owner->res_scale) : -1,\n"
         "                        owner ? owner->width : 0u, owner ? owner->height : 0u,\n"
         "                        owner ? owner->addr : 0u);\n"
         "            std::fflush(stdout);\n"
         "        }\n"
         "        UnregisterSurface(surface_id);\n"
         "    }\n"),
        ("    if (region_owner_id) {\n"
         "        dirty_regions.set({invalid_interval, region_owner_id});\n",
         "    if (region_owner_id) {\n"
         "        dirty_regions.set({invalid_interval, region_owner_id});\n"
         "        VideoCore::NoteGpuWrite(addr, size); // MH4 Genesis ADR-002\n"),
        # S5-06: the bottom screen at scale 1, told by its viewport.
        ("    color_params.res_scale = resolution_scale_factor;\n",
         "    // MH4 Genesis S5-06: the bottom screen at scale 1 (VideoCore::mh4g_bottom_1x). The game\n"
         "    // draws it into the top screen's 240x400 target, rows 80-400, so its viewport tells it\n"
         "    // apart: 240x320, or 248x328 for its passes with a border. Asked for scale 1, the cache\n"
         "    // keeps a second surface at scale 1 for the same memory (GetSurfaceSubRect), and\n"
         "    // FramebufferHelper scales the viewport and the scissor by that surface's scale.\n"
         "    const u32 mh4g_vp_w = static_cast<u32>(viewport_rect.GetWidth());\n"
         "    const u32 mh4g_vp_h = static_cast<u32>(viewport_rect.GetHeight());\n"
         "    // Only the main pass (viewport 240x320). The bordered passes (248x328) are left out:\n"
         "    // ~0.3 ms at 2x, on memory the top screen's bordered passes also use. While the brake\n"
         "    // pauses it (mh4g_bottom_pause), every draw keeps the resolution factor.\n"
         "    const bool mh4g_bottom =\n"
         "        resolution_scale_factor >=\n"
         "            std::max(2u, VideoCore::mh4g_bottom_min_scale.load(std::memory_order_relaxed)) &&\n"
         "        VideoCore::mh4g_bottom_1x.load(std::memory_order_relaxed) &&\n"
         "        VideoCore::mh4g_bottom_pause.load(std::memory_order_relaxed) == 0 &&\n"
         "        mh4g_vp_w == 240 && mh4g_vp_h == 320;\n"
         "    if (!mh4g_bottom && mh4g_vp_w == 240 && mh4g_vp_h == 320) {\n"
         "        // Not applying (another resolution, off or paused): forget the kept surfaces' slots,\n"
         "        // which the cache may hand to other surfaces once they are gone (Mh4gKeepBottom).\n"
         "        VideoCore::mh4g_bottom_color.store(0xFFFFFFFFu, std::memory_order_relaxed);\n"
         "        VideoCore::mh4g_bottom_depth.store(0xFFFFFFFFu, std::memory_order_relaxed);\n"
         "    }\n"
         "    // A surface the size of the target itself, found again by an exact match. Not\n"
         "    // GetSurfaceSubRect, whose fallback copies the params of the largest surface that holds\n"
         "    // the target at another scale: the first console run made ~300 surfaces in a second.\n"
         "    const auto mh4g_bottom_surface = [this](const SurfaceParams& params) {\n"
         "        SurfaceParams exact = params;\n"
         "        exact.width = Common::AlignUp(params.width, 8);\n"
         "        exact.height = Common::AlignUp(params.height, 8);\n"
         "        exact.stride = exact.width;\n"
         "        exact.UpdateParams();\n"
         "        // S5-06 diagnosis (E71): on the first misses, what the region holds.\n"
         "        if (!FindMatch<MatchFlags::Exact>(exact, ScaleMatch::Exact) &&\n"
         "            VideoCore::mh4g_bottom_misses.fetch_add(1, std::memory_order_relaxed) < 6) {\n"
         "            std::printf(\"mh4g-b1 miss addr=%08x %ux%u scale=%u format=%u last=%u\\n\",\n"
         "                        exact.addr, exact.width, exact.height, exact.res_scale,\n"
         "                        static_cast<u32>(exact.pixel_format),\n"
         "                        VideoCore::mh4g_bottom_last.load(std::memory_order_relaxed));\n"
         "            ForEachSurfaceInRegion(exact.addr, exact.size, [&](SurfaceId sid, Surface& s) {\n"
         "                std::printf(\"mh4g-b1   has id=%u addr=%08x %ux%u stride=%u scale=%u \"\n"
         "                            \"format=%u type=%u levels=%u fully_invalid=%d reg=%d\\n\",\n"
         "                            sid.index, s.addr, s.width, s.height, s.stride, s.res_scale,\n"
         "                            static_cast<u32>(s.pixel_format), static_cast<u32>(s.type),\n"
         "                            s.levels, s.IsFullyInvalid() ? 1 : 0,\n"
         "                            True(s.flags & SurfaceFlagBits::Registered) ? 1 : 0);\n"
         "            });\n"
         "            std::fflush(stdout);\n"
         "        }\n"
         "        VideoCore::mh4g_bottom_lookup = true;\n"
         "        const SurfaceId id = GetSurface(exact, ScaleMatch::Exact, false);\n"
         "        VideoCore::mh4g_bottom_lookup = false;\n"
         "        VideoCore::mh4g_bottom_last.store(id.index, std::memory_order_relaxed);\n"
         "        (exact.type == SurfaceType::Color ? VideoCore::mh4g_bottom_color\n"
         "                                          : VideoCore::mh4g_bottom_depth)\n"
         "            .store(id.index, std::memory_order_relaxed);\n"
         "        return id ? std::make_pair(id, slot_surfaces[id].GetScaledSubRect(params))\n"
         "                  : std::make_pair(SurfaceId{}, Common::Rectangle<u32>{});\n"
         "    };\n"
         "    static bool mh4g_was_bottom = false;\n"
         "    if (mh4g_bottom) {\n"
         "        VideoCore::AddLoadStat(VideoCore::LoadStat::BottomDraws, 1);\n"
         "    }\n"
         "    if (mh4g_bottom != mh4g_was_bottom) {\n"
         "        VideoCore::AddLoadStat(VideoCore::LoadStat::BottomSwitches, 1);\n"
         "        mh4g_was_bottom = mh4g_bottom;\n"
         "    }\n"
         "    color_params.res_scale = mh4g_bottom ? 1u : resolution_scale_factor;\n"),
        ("        std::tie(color_id, color_rect) = GetSurfaceSubRect(color_params, ScaleMatch::Exact, false);\n",
         "        std::tie(color_id, color_rect) =\n"
         "            mh4g_bottom ? mh4g_bottom_surface(color_params) // MH4 Genesis S5-06\n"
         "                        : GetSurfaceSubRect(color_params, ScaleMatch::Exact, false);\n"),
        ("        std::tie(depth_id, depth_rect) = GetSurfaceSubRect(depth_params, ScaleMatch::Exact, false);\n",
         "        std::tie(depth_id, depth_rect) =\n"
         "            mh4g_bottom ? mh4g_bottom_surface(depth_params) // MH4 Genesis S5-06\n"
         "                        : GetSurfaceSubRect(depth_params, ScaleMatch::Exact, false);\n"),
        # S3-07: the load report.
        ("void RasterizerCache<T>::ValidateSurface(SurfaceId surface_id, PAddr addr, u32 size) {\n",
         "void RasterizerCache<T>::ValidateSurface(SurfaceId surface_id, PAddr addr, u32 size) {\n"
         "    const VideoCore::LoadTimer mh4g_timer{VideoCore::LoadStat::Validates}; // MH4 Genesis S3-07\n"),
        ("    MICROPROFILE_SCOPE(RasterizerCache_UploadSurface);\n"
         "\n"
         "    const SurfaceParams load_info = surface.FromInterval(interval);\n",
         "    MICROPROFILE_SCOPE(RasterizerCache_UploadSurface);\n"
         "    const u64 mh4g_start = VideoCore::LoadNow(); // MH4 Genesis S3-07\n"
         "\n"
         "    const SurfaceParams load_info = surface.FromInterval(interval);\n"),
        ("        load_info.width * load_info.height * surface.GetInternalBytesPerPixel(), true);\n",
         "        load_info.width * load_info.height * surface.GetInternalBytesPerPixel(), true);\n"
         "    const u64 mh4g_staged = VideoCore::LoadNow(); // MH4 Genesis S3-07\n"),
        ("    DecodeTexture(load_info, load_info.addr, load_info.end, upload_data, staging.mapped,\n"
         "                  runtime.NeedsConversion(surface));\n",
         "    DecodeTexture(load_info, load_info.addr, load_info.end, upload_data, staging.mapped,\n"
         "                  runtime.NeedsConversion(surface));\n"
         "    const u64 mh4g_decoded = VideoCore::LoadNow(); // MH4 Genesis S3-07\n"),
        ("    surface.Upload(upload, staging);\n}\n",
         "    surface.Upload(upload, staging);\n"
         "\n"
         "    // MH4 Genesis S3-07: the load report.\n"
         "    const u64 mh4g_took = VideoCore::LoadNow() - mh4g_start;\n"
         "    VideoCore::AddLoadStat(VideoCore::LoadStat::Uploads, 1);\n"
         "    VideoCore::AddLoadStat(VideoCore::LoadStat::UploadNs, mh4g_took);\n"
         "    VideoCore::AddLoadStat(VideoCore::LoadStat::UploadBytes, load_info.end - load_info.addr);\n"
         "    VideoCore::AddLoadStat(VideoCore::LoadStat::StagingNs, mh4g_staged - mh4g_start);\n"
         "    VideoCore::AddLoadStat(VideoCore::LoadStat::DecodeNs, mh4g_decoded - mh4g_staged);\n"
         "    VideoCore::MaxLoadStat(VideoCore::LoadStat::UploadMaxNs, mh4g_took);\n"
         "}\n"),
        ("void RasterizerCache<T>::DownloadSurface(Surface& surface, SurfaceInterval interval) {\n",
         "void RasterizerCache<T>::DownloadSurface(Surface& surface, SurfaceInterval interval) {\n"
         "    const VideoCore::LoadTimer mh4g_timer{VideoCore::LoadStat::Downloads}; // MH4 Genesis S3-07\n"),
        ("SurfaceId RasterizerCache<T>::CreateSurface(const SurfaceParams& params,\n"
         "                                            const SurfaceFlagBits& initial_flags) {\n",
         "SurfaceId RasterizerCache<T>::CreateSurface(const SurfaceParams& params,\n"
         "                                            const SurfaceFlagBits& initial_flags) {\n"
         "    const VideoCore::LoadTimer mh4g_timer{VideoCore::LoadStat::Creates}; // MH4 Genesis S3-07\n"
         "    if (VideoCore::mh4g_bottom_1x.load(std::memory_order_relaxed)) { // MH4 Genesis S5-06\n"
         "        VideoCore::NoteBottomCreate(params.addr, params.width, params.height, params.stride,\n"
         "                                    params.res_scale, static_cast<u32>(params.pixel_format),\n"
         "                                    static_cast<u32>(params.type));\n"
         "    }\n"),
    ],
    "src/video_core/renderer_vulkan/vk_texture_runtime.cpp": [
        # S5-01: count the copies a draw that samples its own target makes (feedback loop).
        ('#include "video_core/custom_textures/custom_tex_manager.h"\n',
         '#include "video_core/custom_textures/custom_tex_manager.h"\n'
         '#include "video_core/gpu_thread.h"\n'),
        ("vk::ImageView Surface::CopyImageView() noexcept {\n"
         "    auto& copy_handle = handles[Type::Copy];\n",
         "vk::ImageView Surface::CopyImageView() noexcept {\n"
         "    // MH4 Genesis S5-01: a draw that samples its own target copies the whole image first.\n"
         "    VideoCore::AddLoadStat(VideoCore::LoadStat::FeedbackCopies, 1);\n"
         "    VideoCore::AddLoadStat(VideoCore::LoadStat::FeedbackPixels,\n"
         "                           u64{GetScaledWidth()} * GetScaledHeight() * levels);\n"
         "    auto& copy_handle = handles[Type::Copy];\n"),
    ],
    # S5-01 (E80): VK_EXT_attachment_feedback_loop_layout, for draws that sample their own color target.
    "src/video_core/renderer_vulkan/vk_instance.h": [
        ("    bool IsFragmentShaderBarycentricSupported() const {\n"
         "        return fragment_shader_barycentric;\n"
         "    }\n",
         "    bool IsFragmentShaderBarycentricSupported() const {\n"
         "        return fragment_shader_barycentric;\n"
         "    }\n"
         "\n"
         "    /// MH4 Genesis S5-01: true when VK_EXT_attachment_feedback_loop_layout is enabled\n"
         "    bool IsAttachmentFeedbackLoopLayoutSupported() const {\n"
         "        return attachment_feedback_loop_layout;\n"
         "    }\n"),
        ("    bool fragment_shader_barycentric{};\n",
         "    bool fragment_shader_barycentric{};\n"
         "    bool attachment_feedback_loop_layout{}; // MH4 Genesis S5-01\n"),
    ],
    "src/video_core/renderer_vulkan/vk_instance.cpp": [
        # The color formats' images may be a color attachment and sampled in the same pass.
        ("    if (supports_storage && pixel_format == VideoCore::PixelFormat::RGBA8) {\n"
         "        best_usage |= vk::ImageUsageFlagBits::eStorage;\n"
         "    }\n",
         "    if (supports_storage && pixel_format == VideoCore::PixelFormat::RGBA8) {\n"
         "        best_usage |= vk::ImageUsageFlagBits::eStorage;\n"
         "    }\n"
         "    // MH4 Genesis S5-01: a color target a draw also samples stays in the feedback loop layout\n"
         "    // (RenderManager::CreateRenderPass), which needs this usage.\n"
         "    if (attachment_feedback_loop_layout &&\n"
         "        (best_usage & vk::ImageUsageFlagBits::eColorAttachment) &&\n"
         "        (best_usage & vk::ImageUsageFlagBits::eSampled)) {\n"
         "        best_usage |= vk::ImageUsageFlagBits::eAttachmentFeedbackLoopEXT;\n"
         "    }\n"),
        ("        vk::PhysicalDeviceExtendedDynamicState3FeaturesEXT>();\n",
         "        vk::PhysicalDeviceExtendedDynamicState3FeaturesEXT,\n"
         "        vk::PhysicalDeviceAttachmentFeedbackLoopLayoutFeaturesEXT>(); // MH4 Genesis S5-01\n"),
        # 15 was exactly the number of add_extension calls; the profiler build adds one more.
        ("    boost::container::static_vector<const char*, 15> enabled_extensions;\n",
         "    boost::container::static_vector<const char*, 20> enabled_extensions; // MH4 Genesis S5-01\n"),
        ("    const auto family_properties = physical_device.getQueueFamilyProperties();\n",
         "    // MH4 Genesis S5-01 (E80): draws that sample their own color target, without a copy.\n"
         "    const bool has_attachment_feedback_loop_layout =\n"
         "        add_extension(VK_EXT_ATTACHMENT_FEEDBACK_LOOP_LAYOUT_EXTENSION_NAME);\n"
         "\n"
         "    const auto family_properties = physical_device.getQueueFamilyProperties();\n"),
        ("        vk::PhysicalDeviceExtendedDynamicState3FeaturesEXT{},\n"
         "    };\n",
         "        vk::PhysicalDeviceExtendedDynamicState3FeaturesEXT{},\n"
         "        vk::PhysicalDeviceAttachmentFeedbackLoopLayoutFeaturesEXT{}, // MH4 Genesis S5-01\n"
         "    };\n"),
        ("#undef PROP_GET\n#undef FEAT_SET\n",
         "    // MH4 Genesis S5-01 (E80)\n"
         "    if (has_attachment_feedback_loop_layout) {\n"
         "        FEAT_SET(vk::PhysicalDeviceAttachmentFeedbackLoopLayoutFeaturesEXT,\n"
         "                 attachmentFeedbackLoopLayout, attachment_feedback_loop_layout)\n"
         "    } else {\n"
         "        device_chain.unlink<vk::PhysicalDeviceAttachmentFeedbackLoopLayoutFeaturesEXT>();\n"
         "    }\n"
         "\n"
         "#undef PROP_GET\n#undef FEAT_SET\n"),
    ],
    "src/video_core/renderer_vulkan/vk_render_manager.h": [
        ("    vk::UniqueRenderPass CreateRenderPass(vk::Format color, vk::Format depth,\n"
         "                                          vk::AttachmentLoadOp load_op) const;\n",
         "    vk::UniqueRenderPass CreateRenderPass(vk::Format color, vk::Format depth,\n"
         "                                          vk::AttachmentLoadOp load_op,\n"
         "                                          bool color_feedback_loop) const;\n"),
    ],
    "src/video_core/renderer_vulkan/vk_render_manager.cpp": [
        ("        renderpass = CreateRenderPass(color_format, depth_format, load_op);\n",
         "        // MH4 Genesis S5-01: the color attachment in the feedback loop layout when its images\n"
         "        // have that usage (Instance::DetermineTraits).\n"
         "        const bool color_feedback_loop =\n"
         "            static_cast<bool>(instance.GetTraits(color).usage &\n"
         "                              vk::ImageUsageFlagBits::eAttachmentFeedbackLoopEXT);\n"
         "        renderpass = CreateRenderPass(color_format, depth_format, load_op, color_feedback_loop);\n"),
        ("                                                     vk::AttachmentLoadOp load_op) const {\n",
         "                                                     vk::AttachmentLoadOp load_op,\n"
         "                                                     bool color_feedback_loop) const {\n"),
        ("        color_attachment_ref = vk::AttachmentReference{\n"
         "            .attachment = attachment_count++,\n"
         "            .layout = vk::ImageLayout::eGeneral,\n"
         "        };\n",
         "        // MH4 Genesis S5-01 (E80): a draw may sample this target while it renders to it\n"
         "        // (RasterizerVulkan::SyncTextureUnits), which GENERAL does not allow: the pass keeps it\n"
         "        // in the feedback loop layout and goes back to GENERAL at its end.\n"
         "        color_attachment_ref = vk::AttachmentReference{\n"
         "            .attachment = attachment_count++,\n"
         "            .layout = color_feedback_loop ? vk::ImageLayout::eAttachmentFeedbackLoopOptimalEXT\n"
         "                                          : vk::ImageLayout::eGeneral,\n"
         "        };\n"),
        ("    const vk::RenderPassCreateInfo renderpass_info = {\n"
         "        .attachmentCount = attachment_count,\n"
         "        .pAttachments = attachments.data(),\n"
         "        .subpassCount = 1,\n"
         "        .pSubpasses = &subpass,\n"
         "        .dependencyCount = 0,\n"
         "        .pDependencies = nullptr,\n"
         "    };\n",
         "    // MH4 Genesis S5-01 (E80): the self-dependency that lets RasterizerVulkan::Draw record,\n"
         "    // inside the pass, the barrier before a draw that samples its color target. Every pass has\n"
         "    // it, so they all stay compatible with the pipelines and framebuffers made against any of\n"
         "    // them (layouts do not count for compatibility; dependencies do).\n"
         "    const bool mh4g_feedback = instance.IsAttachmentFeedbackLoopLayoutSupported();\n"
         "    const vk::SubpassDependency mh4g_self_dependency = {\n"
         "        .srcSubpass = 0,\n"
         "        .dstSubpass = 0,\n"
         "        .srcStageMask = vk::PipelineStageFlagBits::eColorAttachmentOutput,\n"
         "        .dstStageMask = vk::PipelineStageFlagBits::eFragmentShader,\n"
         "        .srcAccessMask = vk::AccessFlagBits::eColorAttachmentWrite,\n"
         "        .dstAccessMask = vk::AccessFlagBits::eShaderRead,\n"
         "        .dependencyFlags =\n"
         "            vk::DependencyFlagBits::eByRegion | vk::DependencyFlagBits::eFeedbackLoopEXT,\n"
         "    };\n"
         "\n"
         "    const vk::RenderPassCreateInfo renderpass_info = {\n"
         "        .attachmentCount = attachment_count,\n"
         "        .pAttachments = attachments.data(),\n"
         "        .subpassCount = 1,\n"
         "        .pSubpasses = &subpass,\n"
         "        .dependencyCount = mh4g_feedback ? 1u : 0u,\n"
         "        .pDependencies = mh4g_feedback ? &mh4g_self_dependency : nullptr,\n"
         "    };\n"),
    ],
    "src/video_core/renderer_vulkan/vk_graphics_pipeline.cpp": [
        ("        .renderPass = renderpass_cache.GetRenderpass(info.state.attachments.color,\n"
         "                                                     info.state.attachments.depth, false),\n"
         "    };\n",
         "        .renderPass = renderpass_cache.GetRenderpass(info.state.attachments.color,\n"
         "                                                     info.state.attachments.depth, false),\n"
         "    };\n"
         "    // MH4 Genesis S5-01 (E80): any draw may sample its color target in the feedback loop\n"
         "    // layout (RasterizerVulkan::SyncTextureUnits), which the pipeline has to allow.\n"
         "    if (instance.IsAttachmentFeedbackLoopLayoutSupported()) {\n"
         "        pipeline_info.flags |= vk::PipelineCreateFlagBits::eColorAttachmentFeedbackLoopEXT;\n"
         "    }\n"),
    ],
    "src/video_core/gpu.cpp": [
        ('#include "video_core/video_core.h"\n\nnamespace VideoCore {\n',
         '#include "video_core/video_core.h"\n'
         '\n'
         '// MH4 Genesis ADR-002: reads that skipped FlushRegion because the GPU never wrote there.\n'
         'MICROPROFILE_DEFINE(GPU_FlushSkipped, "GPU", "Flush skipped", MP_RGB(100, 255, 100));\n'
         '\n'
         'namespace VideoCore {\n'),
        ("constexpr VAddr VADDR_GPU = 0x1EF00000;\n",
         "constexpr VAddr VADDR_GPU = 0x1EF00000;\n" + TRANSFER_SPAN.rstrip("\n") + "\n"),
        ("// The CPU is about to read what the GPU produced, so the queue has to drain either way.\n"
         "void GPU::FlushRegion(PAddr addr, u32 size) {\n"
         "    SyncGpuThread();\n",
         "// The CPU is about to read what the GPU produced. MH4 Genesis ADR-002: with the async GPU\n"
         "// thread busy, a read of memory the GPU never wrote has nothing to wait for or to download\n"
         "// (the cache's dirty regions are part of what it wrote), so only those reads drain the queue.\n"
         "void GPU::FlushRegion(PAddr addr, u32 size) {\n"
         "    if (impl->gpu_thread && !impl->gpu_thread->IsCurrent() && !impl->gpu_thread->IsIdle() &&\n"
         "        !GpuWrote(addr, size)) {\n"
         "        MICROPROFILE_SCOPE(GPU_FlushSkipped);\n"
         "        return;\n"
         "    }\n"
         "    SyncGpuThread();\n"),
        ("        impl->system.perf_stats->EndGameFrame();\n",
         "        impl->system.perf_stats->EndGameFrame();\n"
         "        NoteGameFrame(); // MH4 Genesis S3-03\n"),
        ("    FlushPendingInvalidate();\n"
         "    impl->gpu_thread->WaitIdle();\n",
         "    FlushPendingInvalidate();\n"
         "    {\n"
         "        const LoadTimer mh4g_timer{LoadStat::Syncs}; // MH4 Genesis S3-07\n"
         "        impl->gpu_thread->WaitIdle();\n"
         "    }\n"),
        ("            memfill[0].control = params.control1;\n",
         "            memfill[0].control = params.control1;\n"
         "            NoteGpuWrite(memfill[0].GetStartAddress(), // MH4 Genesis ADR-002\n"
         "                         FillSpan(memfill[0].GetStartAddress(), memfill[0].GetEndAddress()));\n"),
        ("            memfill[1].control = params.control2;\n",
         "            memfill[1].control = params.control2;\n"
         "            NoteGpuWrite(memfill[1].GetStartAddress(), // MH4 Genesis ADR-002\n"
         "                         FillSpan(memfill[1].GetStartAddress(), memfill[1].GetEndAddress()));\n"),
        ("        display_transfer.flags = params.flags;\n"
         "        display_transfer.trigger.Assign(1);\n",
         "        display_transfer.flags = params.flags;\n"
         "        display_transfer.trigger.Assign(1);\n"
         "        NoteGpuWrite(display_transfer.GetPhysicalOutputAddress(), // MH4 Genesis ADR-002\n"
         "                     TransferOutputSpan(display_transfer));\n"),
        ("        texture_copy.flags = params.flags;\n"
         "        texture_copy.trigger.Assign(1);\n",
         "        texture_copy.flags = params.flags;\n"
         "        texture_copy.trigger.Assign(1);\n"
         "        NoteGpuWrite(texture_copy.GetPhysicalOutputAddress(), // MH4 Genesis ADR-002\n"
         "                     TransferOutputSpan(texture_copy));\n"),
    ],
    "src/video_core/renderer_vulkan/vk_rasterizer.cpp": [
        ("bool ShouldWaitForPipelineBuild(bool async_shaders, [[maybe_unused]] u32 num_vertices) {\n"
         "#ifdef __SWITCH__\n"
         "    return !async_shaders;\n"
         "#else\n"
         "    return !async_shaders || num_vertices <= 6;\n"
         "#endif\n"
         "}\n",
         "bool ShouldWaitForPipelineBuild(bool async_shaders, u32 num_vertices) {\n"
         "    // MH4 Genesis S2-24: with async shaders, draws of up to 6 vertices (fullscreen and\n"
         "    // lighting passes) still wait for their pipeline, as Azahar does off Switch. Skipping them\n"
         "    // left large parts of the screen dark for a moment in new areas (E43).\n"
         "    return !async_shaders || num_vertices <= 6;\n"
         "}\n"
         "\n"
         "// MH4 Genesis S5-01 (E80): SyncTextureUnits bound a draw's own color target in the feedback\n"
         "// loop layout, so Draw records the barrier the draw needs inside the render pass.\n"
         "bool mh4g_feedback_barrier = false;\n"),
        # S5-01 (E80): VideoCore::mh4g_feedback_loop and the load report's counters.
        ('#include "video_core/renderer_vulkan/vk_scheduler.h"\n',
         '#include "video_core/renderer_vulkan/vk_scheduler.h"\n'
         '#include "video_core/gpu_thread.h" // MH4 Genesis S5-01\n'),
        # S5-01 (E80): sample the color target in place, in the feedback loop layout, instead of a copy.
        ("        const vk::ImageView texture_view =\n"
         "            is_feedback_loop ? surface.CopyImageView() : surface.ImageView();\n",
         "        // MH4 Genesis S5-01 (E80): with VK_EXT_attachment_feedback_loop_layout, a draw that\n"
         "        // samples its own color target reads it in place, in the feedback loop layout the\n"
         "        // render pass keeps it in (RenderManager::CreateRenderPass), after a barrier inside the\n"
         "        // pass (Draw). Otherwise, or for a target with mipmaps, Surface::CopyImageView copies\n"
         "        // the whole image first and ends the render pass: ~2 ms a frame at 3x for the colour\n"
         "        // correction's two draws (E80).\n"
         "        if (is_feedback_loop && surface.levels == 1 &&\n"
         "            instance.IsAttachmentFeedbackLoopLayoutSupported() &&\n"
         "            (instance.GetTraits(surface.pixel_format).usage &\n"
         "             vk::ImageUsageFlagBits::eAttachmentFeedbackLoopEXT) &&\n"
         "            VideoCore::mh4g_feedback_loop.load(std::memory_order_relaxed)) {\n"
         "            mh4g_feedback_barrier = true;\n"
         "            VideoCore::AddLoadStat(VideoCore::LoadStat::FeedbackLoops, 1);\n"
         "            update_queue.AddImageSampler(texture_set, texture_index, 0, color_view,\n"
         "                                         sampler.Handle(),\n"
         "                                         vk::ImageLayout::eAttachmentFeedbackLoopOptimalEXT);\n"
         "            continue;\n"
         "        }\n"
         "        const vk::ImageView texture_view =\n"
         "            is_feedback_loop ? surface.CopyImageView() : surface.ImageView();\n"),
        # S5-01 (E80): the barrier between the color writes before the draw and its sampling, inside
        # the render pass (each pass has the self-dependency it needs, CreateRenderPass).
        ("    // Configure viewport and scissor\n",
         "    // MH4 Genesis S5-01 (E80): a draw that samples its color target in the feedback loop\n"
         "    // layout (SyncTextureUnits) waits, inside the pass, for the color writes before it. Inside\n"
         "    // a render pass the barrier must be by region (one-to-one texel to pixel, as the colour\n"
         "    // correction reads).\n"
         "    if (mh4g_feedback_barrier) {\n"
         "        mh4g_feedback_barrier = false;\n"
         "        scheduler.Record([](vk::CommandBuffer cmdbuf) {\n"
         "            const vk::MemoryBarrier barrier = {\n"
         "                .srcAccessMask = vk::AccessFlagBits::eColorAttachmentWrite,\n"
         "                .dstAccessMask = vk::AccessFlagBits::eShaderRead,\n"
         "            };\n"
         "            cmdbuf.pipelineBarrier(vk::PipelineStageFlagBits::eColorAttachmentOutput,\n"
         "                                   vk::PipelineStageFlagBits::eFragmentShader,\n"
         "                                   vk::DependencyFlagBits::eByRegion |\n"
         "                                       vk::DependencyFlagBits::eFeedbackLoopEXT,\n"
         "                                   1, &barrier, 0, nullptr, 0, nullptr);\n"
         "        });\n"
         "    }\n"
         "\n"
         "    // Configure viewport and scissor\n"),
    ],
    # S4-03: the trivial vertex shader (vertices the CPU shaded) of each VideoCore::mh4g_gs mode. The
    # mode is read in ShaderDiskCache, not in CalcExtraConfig, which the disk cache's loading also
    # calls.
    "src/video_core/renderer_vulkan/vk_pipeline_cache.h": [
        ("    Shader trivial_vertex_shader;\n",
         "    Shader trivial_vertex_shader;\n"
         "    Shader mh4g_quaternion_trivial_vertex_shader; // MH4 Genesis S4-03\n"),
    ],
    "src/video_core/renderer_vulkan/vk_pipeline_cache.cpp": [
        ('#include "video_core/shader/generator/spv_fs_shader_gen.h"\n',
         '#include "video_core/shader/generator/spv_fs_shader_gen.h"\n'
         '#include "video_core/shader/generator/profile.h"\n'
         '#include "video_core/gpu_thread.h" // MH4 Genesis S4-03\n'),
        ("PipelineCache::PipelineCache(const Instance& instance_, Scheduler& scheduler_,\n",
         "namespace {\n"
         "// MH4 Genesis S4-03: the trivial vertex shader of the vectors, VideoCore::mh4g_gs's default, for\n"
         "// the vertices the CPU shaded: it passes the normal and the tangent instead of the quaternion.\n"
         "// With fragment barycentrics there are no vectors and it is Dekopon's.\n"
         "std::string Mh4gTrivialVertexShader(bool use_clip_planes, bool vectors) {\n"
         "    Pica::Shader::mh4g_normal_vectors = vectors;\n"
         "    std::string code = GLSL::GenerateTrivialVertexShader(use_clip_planes, true);\n"
         "    Pica::Shader::mh4g_normal_vectors = false;\n"
         "    return code;\n"
         "}\n"
         "} // Anonymous namespace\n"
         "\n"
         "PipelineCache::PipelineCache(const Instance& instance_, Scheduler& scheduler_,\n"),
        ("          GLSL::GenerateTrivialVertexShader(instance.IsShaderClipDistanceSupported(), true)} {\n",
         "          Mh4gTrivialVertexShader(instance.IsShaderClipDistanceSupported(),\n"
         "                                  !instance.IsFragmentShaderBarycentricSupported())},\n"
         "      mh4g_quaternion_trivial_vertex_shader{\n"
         "          instance, vk::ShaderStageFlagBits::eVertex,\n"
         "          GLSL::GenerateTrivialVertexShader(instance.IsShaderClipDistanceSupported(), true)} {\n"),
        ("void PipelineCache::UseTrivialVertexShader() {\n"
         "    current_shaders[ProgramType::VS] = &trivial_vertex_shader;\n"
         "    shader_hashes[ProgramType::VS] = 0;\n"
         "}\n",
         "void PipelineCache::UseTrivialVertexShader() {\n"
         "    // MH4 Genesis S4-03: in VideoCore::mh4g_gs's modes other than the vectors, the trivial vertex\n"
         "    // shader that passes the quaternion, under an id of its own (the disk cache keeps no\n"
         "    // pipeline with it, see GetPipeline).\n"
         "    if (" + GS + " != VideoCore::GsVectors &&\n"
         "        !instance.IsFragmentShaderBarycentricSupported()) {\n"
         "        current_shaders[ProgramType::VS] = &mh4g_quaternion_trivial_vertex_shader;\n"
         "        shader_hashes[ProgramType::VS] = 0x5155415452565300ull;\n"
         "        return;\n"
         "    }\n"
         "    current_shaders[ProgramType::VS] = &trivial_vertex_shader;\n"
         "    shader_hashes[ProgramType::VS] = 0;\n"
         "}\n"),
    ],
    "src/video_core/renderer_vulkan/vk_shader_disk_cache.cpp": [
        ('#include "common/common_paths.h"\n',
         '#include <cstdio>\n'
         '#include <string>\n'
         '#include <string_view>\n'
         '\n'
         '#include "common/common_paths.h"\n'),
        ('#include "video_core/shader/generator/spv_fs_shader_gen.h"\n',
         '#include "video_core/shader/generator/spv_fs_shader_gen.h"\n'
         '#include "video_core/gpu_thread.h" // MH4 Genesis S3-12, S4-02, S4-03\n'
         '#include "video_core/shader/generator/profile.h"\n'),
        ("std::optional<std::pair<u64, Shader* const>> ShaderDiskCache::UseProgrammableVertexShader(\n",
         "namespace {\n"
         "// MH4 Genesis S4-02: VideoCore::mh4g_mul's rule mode is the decompiler's GLSL, which writes\n"
         "// zero since E56, with Azahar's sanitize_mul put back: the product, three NaN tests and three\n"
         "// selections, for --mul rule and the hybrid's A/B. It never reaches the disk cache (MulSalt).\n"
         "// Called on the rasterizer's thread only.\n"
         "std::string MulRule(std::string glsl) {\n"
         "    static constexpr std::string_view zero =\n"
         '        "return mix(product, vec4(0.0), equal(min(abs(lhs), abs(rhs)), vec4(0.0)));";\n'
         "    static constexpr std::string_view rule =\n"
         '        "return mix(product, mix(mix(vec4(0.0), product, isnan(rhs)), product, isnan(lhs)), "\n'
         '        "isnan(product));";\n'
         "    const std::size_t at = glsl.find(zero);\n"
         "    if (at == std::string::npos) {\n"
         "        static bool warned = false;\n"
         "        if (!warned) {\n"
         "            warned = true;\n"
         '            std::printf("mh4g: rule multiplication: no sanitize_mul to replace, the shader "\n'
         '                        "keeps zero\\n");\n'
         "            std::fflush(stdout);\n"
         "        }\n"
         "        return glsl;\n"
         "    }\n"
         "    glsl.replace(at, zero.size(), rule);\n"
         "    return glsl;\n"
         "}\n"
         "\n"
         "// MH4 Genesis S4-03: what a vertex shader of this configuration does with the normal quaternion\n"
         "// in VideoCore::mh4g_gs's mode `gs`, and the salt of its key: 0 for the vectors, the default,\n"
         "// which the disk cache keeps. Only per-fragment lighting changes, and nothing changes on GPUs\n"
         "// with fragment barycentrics.\n"
         "struct Mh4gVsGs {\n"
         "    bool vectors; // the normal and the tangent instead of the quaternion\n"
         "    bool no_gs;   // no geometry shader where Dekopon adds one\n"
         "    u64 salt;\n"
         "};\n"
         "\n"
         "Mh4gVsGs Mh4gVsGsFor(const PicaVSConfig& config, int gs, bool barycentric) {\n"
         "    if (config.state.lighting_disable || barycentric) {\n"
         "        return {false, false, 0};\n"
         "    }\n"
         "    if (gs == VideoCore::GsVectors) {\n"
         "        return {true, true, 0};\n"
         "    }\n"
         "    return gs == 0 ? Mh4gVsGs{false, true, 0x9E3779B97F4A7C15ull}\n"
         "                   : Mh4gVsGs{false, false, 0x44454B4F504F4E47ull};\n"
         "}\n"
         "\n"
         "// The same for a fragment shader: whether it takes the vectors, and the salt of its key. Dekopon's\n"
         "// geometry shader and none give it the same quaternion.\n"
         "std::pair<bool, u64> Mh4gFsGsFor(const FSConfig& config, int gs, bool barycentric) {\n"
         "    if (!config.lighting.enable || barycentric) {\n"
         "        return {false, 0};\n"
         "    }\n"
         "    return gs == VideoCore::GsVectors ? std::pair<bool, u64>{true, 0}\n"
         "                                      : std::pair<bool, u64>{false, 0x5155415445524E53ull};\n"
         "}\n"
         "} // Anonymous namespace\n"
         "\n"
         "std::optional<std::pair<u64, Shader* const>> ShaderDiskCache::UseProgrammableVertexShader(\n"),
        ("    const auto config_hash = config.Hash();\n",
         "    // MH4 Genesis S3-12, S4-03: a mode of VideoCore::mh4g_gs other than the vectors, and S4-02: a\n"
         "    // multiplication other than the user's setting (VideoCore::mh4g_mul), give a vertex shader of\n"
         "    // its own, under a key of its own, that the disk cache does not keep. The modes are read\n"
         "    // once, here, so the key and the shader always agree.\n"
         "    const Mh4gVsGs mh4g_gs =\n"
         "        Mh4gVsGsFor(config, " + GS + ",\n"
         "                    parent.instance.IsFragmentShaderBarycentricSupported());\n"
         "    const u8 mh4g_mul = VideoCore::MulMode(parent.profile.enable_accurate_mul);\n"
         "    const u64 mh4g_mul_salt = VideoCore::MulSalt(mh4g_mul, parent.profile.enable_accurate_mul);\n"
         "    const auto config_hash = config.Hash() ^ mh4g_gs.salt ^ mh4g_mul_salt;\n"),
        ("        ExtraVSConfig extra_config = parent.CalcExtraConfig(config);\n"
         "\n"
         "        auto program =\n"
         "            Common::HashableString(GLSL::GenerateVertexShader(setup, config, extra_config));\n",
         "        ExtraVSConfig extra_config = parent.CalcExtraConfig(config);\n"
         "        // MH4 Genesis S4-02: the multiplication this key was made for (rule: see MulRule).\n"
         "        extra_config.sanitize_mul = mh4g_mul != 0;\n"
         "        // MH4 Genesis S3-12, S4-03: the geometry shader and the normal this key was made for.\n"
         "        if (mh4g_gs.no_gs) {\n"
         "            extra_config.use_geometry_shader = false;\n"
         "        }\n"
         "\n"
         "        Pica::Shader::mh4g_normal_vectors = mh4g_gs.vectors;\n"
         "        std::string mh4g_glsl = GLSL::GenerateVertexShader(setup, config, extra_config);\n"
         "        Pica::Shader::mh4g_normal_vectors = false;\n"
         "        if (mh4g_mul == 1 && !mh4g_glsl.empty()) {\n"
         "            mh4g_glsl = MulRule(std::move(mh4g_glsl));\n"
         "        }\n"
         "        auto program = Common::HashableString(std::move(mh4g_glsl));\n"),
        ("        AppendVSConfigProgram(vs_cache, config, setup, config_hash, spirv_id);\n",
         "        if (mh4g_gs.salt == 0 && mh4g_mul_salt == 0) {\n"
         "            AppendVSConfigProgram(vs_cache, config, setup, config_hash, spirv_id);\n"
         "        }\n"),
        ("                ExtraVSConfig extra_config = parent.CalcExtraConfig(entry->vs_config);\n"
         "\n"
         "                auto program_glsl = Common::HashableString(\n"
         "                    GLSL::GenerateVertexShader(*shader_setup, entry->vs_config, extra_config));\n",
         "                ExtraVSConfig extra_config = parent.CalcExtraConfig(entry->vs_config);\n"
         "                // MH4 Genesis S4-03: the disk cache keeps the shaders of VideoCore::mh4g_gs's\n"
         "                // default, the vectors.\n"
         "                const Mh4gVsGs mh4g_gs =\n"
         "                    Mh4gVsGsFor(entry->vs_config, VideoCore::GsVectors,\n"
         "                                parent.instance.IsFragmentShaderBarycentricSupported());\n"
         "                if (mh4g_gs.no_gs) {\n"
         "                    extra_config.use_geometry_shader = false;\n"
         "                }\n"
         "\n"
         "                Pica::Shader::mh4g_normal_vectors = mh4g_gs.vectors;\n"
         "                auto program_glsl = Common::HashableString(\n"
         "                    GLSL::GenerateVertexShader(*shader_setup, entry->vs_config, extra_config));\n"
         "                Pica::Shader::mh4g_normal_vectors = false;\n"),
        ("    FSConfig fs_config{regs};\n"
         "    fs_config.Canonicalize(parent.profile);\n"
         "    const auto fs_config_hash = fs_config.Hash();\n",
         "    FSConfig fs_config{regs};\n"
         "    fs_config.Canonicalize(parent.profile);\n"
         "    // MH4 Genesis S4-03: in VideoCore::mh4g_gs's default, the vectors, per-fragment lighting takes\n"
         "    // the normal and the tangent instead of the quaternion; the other modes get a key of their\n"
         "    // own that the disk cache does not keep. The mode is read once, here, and handed to the\n"
         "    // generating thread.\n"
         "    const std::pair<bool, u64> mh4g_fs =\n"
         "        Mh4gFsGsFor(fs_config, " + GS + ", parent.profile.has_fragment_shader_barycentric);\n"
         "    const bool mh4g_vectors = mh4g_fs.first;\n"
         "    const bool mh4g_keep = mh4g_fs.second == 0;\n"
         "    const auto fs_config_hash = fs_config.Hash() ^ mh4g_fs.second;\n"),
        ("        parent.shader_workers.QueueWork([fs_config, user, this, &shader, fs_config_hash]() {\n"
         "            std::vector<u32> spirv;\n",
         "        parent.shader_workers.QueueWork([fs_config, user, this, &shader, fs_config_hash,\n"
         "                                         mh4g_vectors, mh4g_keep]() {\n"
         "            std::vector<u32> spirv;\n"
         "            Pica::Shader::mh4g_normal_vectors = mh4g_vectors; // MH4 Genesis S4-03\n"),
        ("            shader.MarkDone();\n"
         "\n"
         "            if (user.IsCacheable()) {\n",
         "            shader.MarkDone();\n"
         "            Pica::Shader::mh4g_normal_vectors = false;\n"
         "\n"
         "            if (user.IsCacheable() && mh4g_keep) {\n"),
        ("        std::vector<u32> spirv;\n"
         "        if (parent.profile.vk_use_spirv_generator &&\n"
         "            !entry->fs_config.UsesSpirvIncompatibleConfig()) {\n",
         "        // MH4 Genesis S4-03: the disk cache keeps the shaders of VideoCore::mh4g_gs's default, the\n"
         "        // vectors.\n"
         "        Pica::Shader::mh4g_normal_vectors =\n"
         "            Mh4gFsGsFor(entry->fs_config, VideoCore::GsVectors,\n"
         "                        parent.profile.has_fragment_shader_barycentric)\n"
         "                .first;\n"
         "        std::vector<u32> spirv;\n"
         "        if (parent.profile.vk_use_spirv_generator &&\n"
         "            !entry->fs_config.UsesSpirvIncompatibleConfig()) {\n"),
        ("        shader.MarkDone();\n"
         "\n"
         "        if (regenerate_file) {\n"
         "            // Append the config and SPIRV to the new file.\n"
         "            AppendFSSPIRV(*regenerate_file, spirv, fs_config_hash);\n",
         "        shader.MarkDone();\n"
         "        Pica::Shader::mh4g_normal_vectors = false;\n"
         "\n"
         "        if (regenerate_file) {\n"
         "            // Append the config and SPIRV to the new file.\n"
         "            AppendFSSPIRV(*regenerate_file, spirv, fs_config_hash);\n"),
        ("    if (regenerate_file) {\n"
         "        // If we are regenerating, replace the old file with the new one.\n"
         "        fs_cache.SwitchMode(CacheFile::CacheOpMode::DELETE);\n",
         "    Pica::Shader::mh4g_normal_vectors = false; // MH4 Genesis S4-03: also after a `continue`\n"
         "    if (regenerate_file) {\n"
         "        // If we are regenerating, replace the old file with the new one.\n"
         "        fs_cache.SwitchMode(CacheFile::CacheOpMode::DELETE);\n"),
        ("            if (parent.instance.UseGeometryShaders() &&\n"
         "                !parent.instance.IsFragmentShaderBarycentricSupported() &&\n"
         "                entry->pl_info.shader_ids[ProgramType::GS]) {\n",
         "            // MH4 Genesis S4-03: since E59 the cache keeps pipelines without the quaternion\n"
         "            // geometry shader (the vectors). One with it comes from an older cache, and its\n"
         "            // vertex shader key now means the vectors, so it is not built.\n"
         "            if (entry->pl_info.shader_ids[ProgramType::GS] != 0 &&\n"
         "                !parent.instance.IsFragmentShaderBarycentricSupported()) {\n"
         "                continue;\n"
         "            }\n"
         "            if (parent.instance.UseGeometryShaders() &&\n"
         "                !parent.instance.IsFragmentShaderBarycentricSupported() &&\n"
         "                entry->pl_info.shader_ids[ProgramType::GS]) {\n"),
        ("    const PicaFixedGSConfig gs_config{regs};\n",
         "    // MH4 Genesis S3-12, S4-03: no geometry shader, except in VideoCore::mh4g_gs's Dekopon mode.\n"
         "    if (" + GS + " != 1 && !parent.instance.IsFragmentShaderBarycentricSupported()) {\n"
         "        return std::make_pair(u64{0}, nullptr);\n"
         "    }\n"
         "    const PicaFixedGSConfig gs_config{regs};\n"),
        ("    if (known_graphic_pipelines.emplace(hash).second) {\n",
         "    // MH4 Genesis S3-12, S4-02, S4-03: pipelines with shaders the disk cache does not keep.\n"
         "    const bool mh4g_keep =\n"
         "        " + GS + " == VideoCore::GsVectors &&\n"
         "        VideoCore::MulSalt(VideoCore::MulMode(parent.profile.enable_accurate_mul),\n"
         "                           parent.profile.enable_accurate_mul) == 0;\n"
         "    if (mh4g_keep && known_graphic_pipelines.emplace(hash).second) {\n"),
    ],
    "src/video_core/shader/generator/glsl_shader_decompiler.cpp": [
        ('            shader.AddLine("return mix(product, mix(mix(vec4(0.0), product, isnan(rhs)), product, "\n'
         '                           "isnan(lhs)), isnan(product));");\n',
         "            // MH4 Genesis S4-02 (E56): the PICA's rule written as min(|a|, |b|) == 0 ? 0 : a * b,\n"
         "            // which nir_opt_algebraic turns into fmulz and NAK into one FMUL.DNZ, instead of three\n"
         "            // NaN tests and three selections per component: 35-39 % less GPU per frame at 1x, the\n"
         "            // same image. It differs only in 0 x NaN (0) and the sign of a zero product. This file\n"
         "            // is part of the shader cache version: the cached vertex programs regenerate once.\n"
         '            shader.AddLine("return mix(product, vec4(0.0), equal(min(abs(lhs), abs(rhs)), "\n'
         '                           "vec4(0.0)));");\n'),
    ],
    # S4-03: the normal and the tangent instead of the quaternion (VideoCore::mh4g_gs's vectors), in
    # the shaders generated while Pica::Shader::mh4g_normal_vectors is set on the generating thread.
    "src/video_core/shader/generator/profile.h": [
        ("    auto operator<=>(const Profile&) const = default;\n"
         "};\n",
         "    auto operator<=>(const Profile&) const = default;\n"
         "};\n"
         "\n"
         "// MH4 Genesis S4-03: set by the Vulkan shader cache on the thread that generates a shader of\n"
         "// per-fragment lighting in VideoCore::mh4g_gs's vectors mode: the vertex shaders pass the normal\n"
         "// and the tangent instead of the normal quaternion, and the fragment shaders take them. False\n"
         "// everywhere else, so a shader made without the cache's say (OpenGL, the geometry shaders) is\n"
         "// Dekopon's.\n"
         "inline thread_local bool mh4g_normal_vectors = false;\n"),
    ],
    "src/video_core/shader/generator/glsl_shader_gen.cpp": [
        ('#include "video_core/shader/generator/shader_gen.h"\n',
         '#include "video_core/shader/generator/shader_gen.h"\n'
         '#include "video_core/shader/generator/profile.h"\n'),
        ("static std::string GetVertexInterfaceDeclaration(bool is_output, bool use_clip_planes,\n",
         r'''// MH4 Genesis S4-03: with Pica::Shader::mh4g_normal_vectors, the vertex shader passes the normal
// and the tangent the quaternion turns the surface's z and x axes into, instead of the quaternion.
// q and -q are the same rotation, so the fragment shader interpolates vectors that never flip sign
// within a triangle, and the quaternion fix-up geometry shader is not needed. The normal and the
// tangent's x ride in normquat, the tangent's y and z in mh4g_tangent_yz. The rotation is the
// fragment shader's quaternion_rotate.
static std::string Mh4gNormalVectors(std::string_view quaternion) {
    return fmt::format(
        "    vec4 mh4g_q = normalize({});\n"
        "    vec3 mh4g_n = vec3(0.0, 0.0, 1.0) + 2.0 * cross(mh4g_q.xyz, cross(mh4g_q.xyz, "
        "vec3(0.0, 0.0, 1.0)) + mh4g_q.w * vec3(0.0, 0.0, 1.0));\n"
        "    vec3 mh4g_t = vec3(1.0, 0.0, 0.0) + 2.0 * cross(mh4g_q.xyz, cross(mh4g_q.xyz, "
        "vec3(1.0, 0.0, 0.0)) + mh4g_q.w * vec3(1.0, 0.0, 0.0));\n"
        "    normquat = vec4(mh4g_n, mh4g_t.x);\n"
        "    mh4g_tangent_yz = mh4g_t.yz;\n",
        quaternion);
}

static std::string GetVertexInterfaceDeclaration(bool is_output, bool use_clip_planes,
'''),
        ('    append_variable("vec3 view", ATTRIBUTE_VIEW);\n',
         '    append_variable("vec3 view", ATTRIBUTE_VIEW);\n'
         '    if (Pica::Shader::mh4g_normal_vectors) {\n'
         "        // MH4 Genesis S4-03: the tangent's y and z, after view (see Mh4gNormalVectors).\n"
         '        append_variable("vec2 mh4g_tangent_yz", ATTRIBUTE_VIEW + 1);\n'
         '    }\n'),
        ("    normquat = vert_normquat;\n"
         "    view = vert_view;\n",
         r''')";
    // MH4 Genesis S4-03: the normal and the tangent instead of the quaternion.
    out += Pica::Shader::mh4g_normal_vectors ? Mh4gNormalVectors("vert_normquat")
                                             : std::string{"    normquat = vert_normquat;\n"};
    out += R"(    view = vert_view;
'''),
        ('        out += "    normquat = GetVertexQuaternion();\\n";\n',
         r'''        // MH4 Genesis S4-03: the normal and the tangent instead of the quaternion.
        out += Pica::Shader::mh4g_normal_vectors
                   ? Mh4gNormalVectors("GetVertexQuaternion()")
                   : std::string{"    normquat = GetVertexQuaternion();\n"};
'''),
    ],
    "src/video_core/shader/generator/glsl_fs_shader_gen.cpp": [
        ('    define_input("vec3 view", Semantic::View);\n',
         '    define_input("vec3 view", Semantic::View);\n'
         "    if (Pica::Shader::mh4g_normal_vectors && config.lighting.enable &&\n"
         "        !use_fragment_shader_barycentric) {\n"
         "        // MH4 Genesis S4-03: the tangent's y and z, after view (see WriteLighting).\n"
         '        define_input("vec2 mh4g_tangent_yz", static_cast<Semantic>(8));\n'
         "    }\n"),
        ("    // Rotate the surface-local normal by the interpolated normal quaternion to convert it to\n"
         "    // eyespace.\n"
         '    out += "vec4 normalized_normquat = normalize(normquat);\\n"\n'
         '           "vec3 normal = quaternion_rotate(normalized_normquat, surface_normal);\\n"\n'
         '           "vec3 tangent = quaternion_rotate(normalized_normquat, surface_tangent);\\n";\n',
         r'''    if (Pica::Shader::mh4g_normal_vectors && !use_fragment_shader_barycentric) {
        // MH4 Genesis S4-03: the vertex shader passed the normal and the tangent already rotated
        // (Mh4gNormalVectors in glsl_shader_gen.cpp). Interpolation leaves them a little short and
        // not quite square, so they are normalized and the tangent made perpendicular again; with
        // the bitangent, n x t, they are the frame the quaternion's rotation gives.
        out += "vec3 mh4g_n = normalize(normquat.xyz);\n"
               "vec3 mh4g_t = vec3(normquat.w, mh4g_tangent_yz);\n"
               "mh4g_t = normalize(mh4g_t - mh4g_n * dot(mh4g_n, mh4g_t));\n"
               "mat3 mh4g_frame = mat3(mh4g_t, cross(mh4g_n, mh4g_t), mh4g_n);\n"
               "vec3 normal = mh4g_frame * surface_normal;\n"
               "vec3 tangent = mh4g_frame * surface_tangent;\n";
    } else {
        // Rotate the surface-local normal by the interpolated normal quaternion to convert it to
        // eyespace.
        out += "vec4 normalized_normquat = normalize(normquat);\n"
               "vec3 normal = quaternion_rotate(normalized_normquat, surface_normal);\n"
               "vec3 tangent = quaternion_rotate(normalized_normquat, surface_tangent);\n";
    }
'''),
    ],
    "src/video_core/shader/generator/spv_fs_shader_gen.h": [
        ("    Id normquat_id{};\n"
         "    Id view_id{};\n",
         "    Id normquat_id{};\n"
         "    Id view_id{};\n"
         "    Id mh4g_tangent_id{}; // MH4 Genesis S4-03\n"),
    ],
    "src/video_core/shader/generator/spv_fs_shader_gen.cpp": [
        ("constexpr u32 SPIRV_VERSION_1_3 = 0x00010300;\n",
         "constexpr u32 SPIRV_VERSION_1_3 = 0x00010300;\n"
         "\n"
         "// MH4 Genesis S4-03: whether this fragment shader takes the normal and the tangent already\n"
         "// rotated (Pica::Shader::mh4g_normal_vectors, see Mh4gNormalVectors in glsl_shader_gen.cpp).\n"
         "static bool Mh4gVectors(const FSConfig& config, bool barycentric) {\n"
         "    return Pica::Shader::mh4g_normal_vectors && config.lighting.enable && !barycentric;\n"
         "}\n"),
        ("    const Id normalized_normquat{OpNormalize(vec_ids.Get(4), normquat)};\n"
         "    const Id normal{quaternion_rotate(normalized_normquat, surface_normal)};\n"
         "    const Id tangent{quaternion_rotate(normalized_normquat, surface_tangent)};\n",
         "    Id normal{};\n"
         "    Id tangent{};\n"
         "    if (Mh4gVectors(config, use_fragment_shader_barycentric)) {\n"
         "        // MH4 Genesis S4-03: the vertex shader passed the normal and the tangent already\n"
         "        // rotated, the tangent's x in normquat.w. Normalized, the tangent made perpendicular\n"
         "        // again and the bitangent n x t, they are the frame the quaternion's rotation gives.\n"
         "        const Id n{OpNormalize(vec_ids.Get(3),\n"
         "                               OpVectorShuffle(vec_ids.Get(3), normquat, normquat, 0, 1, 2))};\n"
         "        const Id t_yz{OpLoad(vec_ids.Get(2), mh4g_tangent_id)};\n"
         "        const Id t_in{OpCompositeConstruct(vec_ids.Get(3), OpCompositeExtract(f32_id, normquat, 3),\n"
         "                                           OpCompositeExtract(f32_id, t_yz, 0),\n"
         "                                           OpCompositeExtract(f32_id, t_yz, 1))};\n"
         "        const Id t_along_n{OpVectorTimesScalar(vec_ids.Get(3), n, OpDot(f32_id, n, t_in))};\n"
         "        const Id t{OpNormalize(vec_ids.Get(3), OpFSub(vec_ids.Get(3), t_in, t_along_n))};\n"
         "        const Id b{OpCross(vec_ids.Get(3), n, t)};\n"
         "        const auto frame = [&](Id v) -> Id {\n"
         "            const Id along_t{OpVectorTimesScalar(vec_ids.Get(3), t, OpCompositeExtract(f32_id, v, 0))};\n"
         "            const Id along_b{OpVectorTimesScalar(vec_ids.Get(3), b, OpCompositeExtract(f32_id, v, 1))};\n"
         "            const Id along_n{OpVectorTimesScalar(vec_ids.Get(3), n, OpCompositeExtract(f32_id, v, 2))};\n"
         "            return OpFAdd(vec_ids.Get(3), along_t, OpFAdd(vec_ids.Get(3), along_b, along_n));\n"
         "        };\n"
         "        normal = frame(surface_normal);\n"
         "        tangent = frame(surface_tangent);\n"
         "    } else {\n"
         "        const Id normalized_normquat{OpNormalize(vec_ids.Get(4), normquat)};\n"
         "        normal = quaternion_rotate(normalized_normquat, surface_normal);\n"
         "        tangent = quaternion_rotate(normalized_normquat, surface_tangent);\n"
         "    }\n"),
        ("    if (use_fragment_shader_barycentric) {\n"
         "        interface_ids.push_back(gl_bary_coord_id);\n"
         "    }\n",
         "    if (use_fragment_shader_barycentric) {\n"
         "        interface_ids.push_back(gl_bary_coord_id);\n"
         "    }\n"
         "    if (Mh4gVectors(config, use_fragment_shader_barycentric)) {\n"
         "        interface_ids.push_back(mh4g_tangent_id); // MH4 Genesis S4-03\n"
         "    }\n"),
        ("    view_id = DefineInput(vec_ids.Get(3), 7);\n",
         "    view_id = DefineInput(vec_ids.Get(3), 7);\n"
         "    if (Mh4gVectors(config, use_fragment_shader_barycentric)) {\n"
         "        mh4g_tangent_id = DefineInput(vec_ids.Get(2), 8); // MH4 Genesis S4-03\n"
         "    }\n"),
        # S5-02 (E83): round to a whole number without OpRound, which NAK makes a quarter-rate F2F on
        # Maxwell. The same result bit for bit: fround_even, ties to even, for |v * 255| < 2^22.
        ("Id FragmentModule::Byteround(Id variable_id, u32 size) {\n"
         "    if (size > 1) {\n"
         "        const Id scaled_vec_id{\n"
         "            OpVectorTimesScalar(vec_ids.Get(size), variable_id, ConstF32(255.f))};\n"
         "        const Id rounded_id{OpRound(vec_ids.Get(size), scaled_vec_id)};\n"
         "        return OpVectorTimesScalar(vec_ids.Get(size), rounded_id, ConstF32(1.f / 255.f));\n"
         "    } else {\n"
         "        const Id rounded_id{OpRound(f32_id, OpFMul(f32_id, variable_id, ConstF32(255.f)))};\n"
         "        return OpFMul(f32_id, rounded_id, ConstF32(1.f / 255.f));\n"
         "    }\n"
         "}\n",
         "Id FragmentModule::Byteround(Id variable_id, u32 size) {\n"
         "    // MH4 Genesis S5-02 (E83): round(v * 255) / 255 without OpRound. Mesa makes OpRound an\n"
         "    // fround_even, which NAK emits below SM70 as F2F in the conversion unit, a quarter of the\n"
         "    // FMA rate on Maxwell: with ~30 a fragment (every TEV stage's output, the primary and the\n"
         "    // final colour) they cost ~6 ms a frame at 3x in the field (E83, knock-out 512). Adding and\n"
         "    // subtracting 1.5 * 2^23 rounds to the nearest whole number with ties to even, as\n"
         "    // fround_even does, exactly while |v * 255| < 2^22. NoContraction on both steps keeps NIR\n"
         "    // from folding them away or fusing the product into the addition.\n"
         "    const Id type{size > 1 ? vec_ids.Get(size) : f32_id};\n"
         "    const Id magic{size == 4   ? ConstF32(12582912.f, 12582912.f, 12582912.f, 12582912.f)\n"
         "                   : size == 3 ? ConstF32(12582912.f, 12582912.f, 12582912.f)\n"
         "                   : size == 2 ? ConstF32(12582912.f, 12582912.f)\n"
         "                               : ConstF32(12582912.f)};\n"
         "    const Id scaled{size > 1 ? OpVectorTimesScalar(type, variable_id, ConstF32(255.f))\n"
         "                             : OpFMul(type, variable_id, ConstF32(255.f))};\n"
         "    const Id up{OpFAdd(type, scaled, magic)};\n"
         "    Decorate(up, spv::Decoration::NoContraction);\n"
         "    const Id rounded{OpFSub(type, up, magic)};\n"
         "    Decorate(rounded, spv::Decoration::NoContraction);\n"
         "    return size > 1 ? OpVectorTimesScalar(type, rounded, ConstF32(1.f / 255.f))\n"
         "                    : OpFMul(type, rounded, ConstF32(1.f / 255.f));\n"
         "}\n"),
    ],
    "src/video_core/renderer_vulkan/renderer_vulkan.cpp": [
        ('#include "video_core/gpu.h"\n',
         '#include "video_core/gpu.h"\n'
         '#include "video_core/gpu_thread.h"\n'),
        ("void RendererVulkan::SwapBuffers() {\n"
         "    system.perf_stats->StartSwap();\n",
         "void RendererVulkan::SwapBuffers() {\n"
         "    VideoCore::NotePresent(); // MH4 Genesis S3-07\n"
         "    system.perf_stats->StartSwap();\n"),
        ("    if (!screenRendered) {\n"
         "        scheduler.Finish();\n"
         "    }\n",
         "    if (!screenRendered) {\n"
         "        // MH4 Genesis ADR-002: submit without waiting for the GPU, as the presenting path\n"
         "        // does. Finish here made the GPU thread wait for the whole GPU on every VBlank that\n"
         "        // repeated a frame (E33).\n"
         "        scheduler.Flush();\n"
         "    }\n"),
    ],
}


def pinned(tree, path):
    """The file as the pinned Dekopon commit has it."""
    return subprocess.run(["git", "-C", tree, "show", f"HEAD:{path}"], check=True,
                          capture_output=True, text=True).stdout


def apply(path, text):
    """The text with this patch's edits for path applied (unchanged for other files)."""
    for old, new in EDITS.get(path, []):
        count = text.count(old)
        if count != 1:
            sys.exit(f"{path}: 0006 anchor found {count} times:\n{old}")
        text = text.replace(old, new)
    return text


def main():
    tree, out_path = sys.argv[1], sys.argv[2]
    out = []
    for path in EDITS:
        original = pinned(tree, path)
        out.extend(difflib.unified_diff(original.splitlines(keepends=True),
                                        apply(path, original).splitlines(keepends=True),
                                        fromfile=f"a/{path}", tofile=f"b/{path}"))
    with open(out_path, "w", newline="\n") as f:
        f.writelines(out)
    print(f"wrote {out_path}: {len(out)} lines")


if __name__ == "__main__":
    main()
