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
- S3-12: VideoCore::mh4g_no_gs turns off the quaternion fix-up geometry shader of per-fragment
  lighting at run time (PipelineCache::CalcExtraConfig, ShaderDiskCache): its vertex shaders and
  pipelines get keys of their own and are not written to the disk cache.
- S4-02: VideoCore::mh4g_mul picks how the vertex shaders translated from the PICA multiply: plain,
  the PICA's rule as Azahar writes it, or zero, the same rule written so that NAK makes each product
  one FMUL.DNZ. A mode other than the setting's gets keys of its own and stays out of the disk
  cache, as with mh4g_no_gs. Since E56 (35-39 % less GPU per frame at 1x, the same image) the
  decompiler writes zero, so Accurate Multiplication means zero. Changing the decompiler changes the
  shader cache version (GenerateSCMRev.cmake): Dekopon regenerates the cached vertex programs from
  their configs once. Azahar's rule, for --mul rule and --ab, is made in ShaderDiskCache from the
  zero GLSL.
- S4-03: VideoCore::mh4g_lean_gs makes the quaternion geometry shader lean: the vertex shader maps
  the PICA's outputs as it does without a geometry shader, and one small geometry shader copies them
  and aligns the quaternions' signs within each triangle, as Dekopon's does after mapping every
  corner. Its shaders and pipelines get keys of their own and stay out of the disk cache.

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

// MH4 Genesis S3-12: no quaternion fix-up geometry shader for per-fragment lighting, which Dekopon
// adds on GPUs without fragment barycentrics (Maxwell). The hybrid sets it (--no-gs, --ab). Vertex
// shaders and pipelines made while it is set get keys of their own and stay out of the disk cache,
// so turning it off again goes back to the shaders with the geometry shader.
inline std::atomic<bool> mh4g_no_gs{false};

// MH4 Genesis S4-03: the same geometry shader made lean. The vertex shader maps the PICA's outputs
// as it does without a geometry shader (the mh4g_no_gs vertex shader), and the geometry shader only
// copies them and turns the quaternions of vertices 1 and 2 to vertex 0's side, as Dekopon's does
// after mapping every corner itself: the same image with the mapping done once per vertex instead
// of once per triangle corner. The hybrid sets it (--lean-gs, --ab). Its shaders and pipelines get
// keys of their own and stay out of the disk cache, as with mh4g_no_gs.
inline std::atomic<bool> mh4g_lean_gs{false};

// MH4 Genesis S4-02: how the vertex shaders translated from the PICA multiply (MulMode): 0 plain
// (Accurate Multiplication off), 1 the PICA's rule as Azahar writes it (per component, the product,
// three NaN tests and three selections), 2 zero: the rule written as `min(|a|, |b|) == 0 ? 0 : a * b`,
// which NIR turns into fmulz and NAK into a single FMUL.DNZ. Zero differs from Azahar's rule only in
// 0 x NaN, which gives 0, and in the sign of a zero product. Since E56 the decompiler writes zero,
// so Accurate Multiplication on means zero. -1 follows the user's setting. The hybrid sets it
// (--mul, --ab). As with mh4g_no_gs, a mode other than the setting's gets keys of its own (MulSalt)
// and stays out of the disk cache, whose entries are always the setting's mode.
inline std::atomic<int> mh4g_mul{-1};

[[nodiscard]] inline u8 MulMode(bool accurate_mul) {
    const int mode = mh4g_mul.load(std::memory_order_relaxed);
    return static_cast<u8>(mode >= 0 && mode <= 2 ? mode : (accurate_mul ? 2 : 0));
}

[[nodiscard]] inline u64 MulSalt(u8 mode, bool accurate_mul) {
    return mode == (accurate_mul ? 2 : 0) ? 0 : 0xC2B2AE3D27D4EB4Full * (u64{mode} + 1);
}

} // namespace VideoCore
'''

NO_GS = "VideoCore::mh4g_no_gs.load(std::memory_order_relaxed)"
LEAN_GS = "VideoCore::mh4g_lean_gs.load(std::memory_order_relaxed)"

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
         '#include <iterator>\n'
         '#include <mutex>\n'
         '#include <boost/icl/interval_set.hpp>\n'),
        ("void GPUThread::WaitIdle() {\n",
         GPU_WRITTEN_IMPL.lstrip("\n") + "void GPUThread::WaitIdle() {\n"),
    ],
    "src/video_core/rasterizer_cache/rasterizer_cache.h": [
        ('#include "video_core/custom_textures/custom_tex_manager.h"\n',
         '#include "video_core/custom_textures/custom_tex_manager.h"\n'
         '#include "video_core/gpu_thread.h"\n'),
        ("    if (region_owner_id) {\n"
         "        dirty_regions.set({invalid_interval, region_owner_id});\n",
         "    if (region_owner_id) {\n"
         "        dirty_regions.set({invalid_interval, region_owner_id});\n"
         "        VideoCore::NoteGpuWrite(addr, size); // MH4 Genesis ADR-002\n"),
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
         "    const VideoCore::LoadTimer mh4g_timer{VideoCore::LoadStat::Creates}; // MH4 Genesis S3-07\n"),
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
         "}\n"),
    ],
    # S3-12: the geometry shader switch. S4-03: the lean geometry shader takes the vertex shader that
    # maps the PICA's outputs, the one without a geometry shader.
    "src/video_core/renderer_vulkan/vk_pipeline_cache.cpp": [
        ('#include "video_core/shader/generator/spv_fs_shader_gen.h"\n',
         '#include "video_core/shader/generator/spv_fs_shader_gen.h"\n'
         '#include "video_core/gpu_thread.h" // MH4 Genesis S3-12, S4-03\n'),
        ("    const bool use_geometry_shader = instance.UseGeometryShaders() &&\n"
         "                                     !config.state.lighting_disable &&\n",
         "    const bool use_geometry_shader = instance.UseGeometryShaders() &&\n"
         "                                     !" + NO_GS + " &&\n"
         "                                     !" + LEAN_GS + " &&\n"
         "                                     !config.state.lighting_disable &&\n"),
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
         '#include "video_core/gpu_thread.h" // MH4 Genesis S3-12, S4-02, S4-03\n'),
        ("std::optional<std::pair<u64, Shader* const>> ShaderDiskCache::UseProgrammableVertexShader(\n",
         "namespace {\n"
         "// MH4 Genesis S4-03: the lean quaternion geometry shader (VideoCore::mh4g_lean_gs). Its vertex\n"
         "// shader is the one without a geometry shader, which writes the final outputs (EmitVtx in\n"
         "// GenerateVertexShader), so this one reads them by location, copies them, and turns the\n"
         "// quaternions of vertices 1 and 2 to vertex 0's side, as EmitPrim in GetGSCommonSource does\n"
         "// after mapping every corner itself. One shader serves every configuration.\n"
         "std::string LeanGeometryShader(bool clip) {\n"
         "    const auto in = [](u32 location, std::string_view type, std::string_view name) {\n"
         '        return "layout(location = " + std::to_string(location) + ") in " + std::string{type} +\n'
         '               " in_" + std::string{name} + "[];\\n" + "layout(location = " +\n'
         '               std::to_string(location) + ") out " + std::string{type} + " " +\n'
         '               std::string{name} + ";\\n";\n'
         "    };\n"
         '    std::string out = "#extension GL_ARB_separate_shader_objects : enable\\n"\n'
         '                      "layout(triangles) in;\\n"\n'
         '                      "layout(triangle_strip, max_vertices = 3) out;\\n";\n'
         '    out += in(ATTRIBUTE_COLOR, "vec4", "primary_color");\n'
         '    out += in(ATTRIBUTE_TEXCOORD0, "vec2", "texcoord0");\n'
         '    out += in(ATTRIBUTE_TEXCOORD1, "vec2", "texcoord1");\n'
         '    out += in(ATTRIBUTE_TEXCOORD2, "vec2", "texcoord2");\n'
         '    out += in(ATTRIBUTE_TEXCOORD0_W, "float", "texcoord0_w");\n'
         '    out += in(ATTRIBUTE_NORMQUAT, "vec4", "normquat");\n'
         '    out += in(ATTRIBUTE_VIEW, "vec3", "view");\n'
         '    const std::string clip_decl = clip ? "    float gl_ClipDistance[2];\\n" : "";\n'
         '    out += "in gl_PerVertex {\\n    vec4 gl_Position;\\n" + clip_decl + "} gl_in[];\\n";\n'
         '    out += "out gl_PerVertex {\\n    vec4 gl_Position;\\n" + clip_decl + "};\\n";\n'
         '    out += "void Corner(int i, vec4 quat) {\\n"\n'
         '           "    gl_Position = gl_in[i].gl_Position;\\n";\n'
         "    if (clip) {\n"
         '        out += "    gl_ClipDistance[0] = gl_in[i].gl_ClipDistance[0];\\n"\n'
         '               "    gl_ClipDistance[1] = gl_in[i].gl_ClipDistance[1];\\n";\n'
         "    }\n"
         '    out += "    primary_color = in_primary_color[i];\\n"\n'
         '           "    texcoord0 = in_texcoord0[i];\\n"\n'
         '           "    texcoord1 = in_texcoord1[i];\\n"\n'
         '           "    texcoord2 = in_texcoord2[i];\\n"\n'
         '           "    texcoord0_w = in_texcoord0_w[i];\\n"\n'
         '           "    normquat = quat;\\n"\n'
         '           "    view = in_view[i];\\n"\n'
         '           "    EmitVertex();\\n"\n'
         '           "}\\n"\n'
         '           "void main() {\\n"\n'
         '           "    vec4 q0 = in_normquat[0];\\n"\n'
         '           "    vec4 q1 = in_normquat[1];\\n"\n'
         '           "    vec4 q2 = in_normquat[2];\\n"\n'
         '           "    Corner(0, q0);\\n"\n'
         '           "    Corner(1, mix(q1, -q1, bvec4(dot(q0, q1) < 0.0)));\\n"\n'
         '           "    Corner(2, mix(q2, -q2, bvec4(dot(q0, q2) < 0.0)));\\n"\n'
         '           "    EndPrimitive();\\n"\n'
         '           "}\\n";\n'
         "    return out;\n"
         "}\n"
         "\n"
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
         "} // Anonymous namespace\n"
         "\n"
         "std::optional<std::pair<u64, Shader* const>> ShaderDiskCache::UseProgrammableVertexShader(\n"),
        ("    const auto config_hash = config.Hash();\n",
         "    // MH4 Genesis S3-12: without the geometry shader, a vertex shader of its own, under a key\n"
         "    // of its own, that the disk cache does not keep. S4-02: the same for a multiplication other\n"
         "    // than the user's setting (VideoCore::mh4g_mul). S4-03: the lean geometry shader takes that\n"
         "    // same vertex shader (CalcExtraConfig), so it shares its key.\n"
         "    const bool mh4g_no_gs = " + NO_GS + " || " + LEAN_GS + ";\n"
         "    const u8 mh4g_mul = VideoCore::MulMode(parent.profile.enable_accurate_mul);\n"
         "    const u64 mh4g_mul_salt = VideoCore::MulSalt(mh4g_mul, parent.profile.enable_accurate_mul);\n"
         "    const auto config_hash =\n"
         "        config.Hash() ^ (mh4g_no_gs ? 0x9E3779B97F4A7C15ull : 0) ^ mh4g_mul_salt;\n"),
        ("        ExtraVSConfig extra_config = parent.CalcExtraConfig(config);\n"
         "\n"
         "        auto program =\n"
         "            Common::HashableString(GLSL::GenerateVertexShader(setup, config, extra_config));\n",
         "        ExtraVSConfig extra_config = parent.CalcExtraConfig(config);\n"
         "        // MH4 Genesis S4-02: the multiplication this key was made for (rule: see MulRule).\n"
         "        extra_config.sanitize_mul = mh4g_mul != 0;\n"
         "\n"
         "        std::string mh4g_glsl = GLSL::GenerateVertexShader(setup, config, extra_config);\n"
         "        if (mh4g_mul == 1 && !mh4g_glsl.empty()) {\n"
         "            mh4g_glsl = MulRule(std::move(mh4g_glsl));\n"
         "        }\n"
         "        auto program = Common::HashableString(std::move(mh4g_glsl));\n"),
        ("        AppendVSConfigProgram(vs_cache, config, setup, config_hash, spirv_id);\n",
         "        if (!mh4g_no_gs && mh4g_mul_salt == 0) {\n"
         "            AppendVSConfigProgram(vs_cache, config, setup, config_hash, spirv_id);\n"
         "        }\n"),
        ("    const PicaFixedGSConfig gs_config{regs};\n",
         "    if (" + NO_GS + ") {\n"
         "        return std::make_pair(u64{0}, nullptr); // MH4 Genesis S3-12: no geometry shader\n"
         "    }\n"
         "    if (" + LEAN_GS + " && parent.instance.UseGeometryShaders() &&\n"
         "        !parent.instance.IsFragmentShaderBarycentricSupported()) {\n"
         "        // MH4 Genesis S4-03: the lean geometry shader, one for every configuration, under a key\n"
         "        // of its own that the disk cache does not keep.\n"
         "        const bool clip = parent.profile.has_clip_planes;\n"
         "        const u64 lean_hash = 0x4C45414E5F475300ull | u64{clip};\n"
         "        auto [it, new_shader] = fixed_geometry_shaders.try_emplace(lean_hash, parent.instance);\n"
         "        auto& shader = it->second;\n"
         "        if (new_shader) {\n"
         "            VideoCore::NotifyShaderCompileBegin();\n"
         "            parent.shader_workers.QueueWork([this, &shader, clip]() {\n"
         "                const auto spirv =\n"
         "                    CompileGLSL(LeanGeometryShader(clip), vk::ShaderStageFlagBits::eGeometry);\n"
         "                shader.module = CompileSPV(spirv, parent.instance.GetDevice());\n"
         "                shader.MarkDone();\n"
         "                VideoCore::NotifyShaderCompileEnd();\n"
         "            });\n"
         "        }\n"
         "        return std::make_pair(lean_hash, &shader);\n"
         "    }\n"
         "    const PicaFixedGSConfig gs_config{regs};\n"),
        ("    if (known_graphic_pipelines.emplace(hash).second) {\n",
         "    // MH4 Genesis S3-12, S4-02, S4-03: pipelines with shaders the disk cache does not keep.\n"
         "    const bool mh4g_keep =\n"
         "        !" + NO_GS + " && !" + LEAN_GS + " &&\n"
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
