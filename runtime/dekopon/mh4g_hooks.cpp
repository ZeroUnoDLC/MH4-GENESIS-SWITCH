// MH4 Genesis S3-06: see mh4g_hooks.h. The hooks run on the emulation thread, inside the guest
// code; the hybrid changes their settings on the same thread (MH4G::AfterRunLoop).
#include "mh4g_hooks.h"

#include <cstring>
#include <iterator>

#include <fmt/format.h>

#include "core/core.h"
#include "core/memory.h"

// Last: it defines short macros (R, rd32...) for the generated code.
#include "recomp.h"

// patches/0002: the code library's set_hook. Nonzero if addr is one of its hook points.
extern "C" int mh4g_set_hook(u32 addr, RHookFn hook);

namespace MH4G::Hooks {

namespace {

// EUR v1.1.0 addresses: upstream's USA v1.3.0 ones moved by config/shifts/eur_v110.txt, the same
// as the hook points in the game's C of E26 (RC_HOOK_POINT ... fb_<address>).
constexpr u32 FRAME_TIMING = 0x00644320; // sMain::updateFrameTiming (USA 0x006442f8)
constexpr u32 SMAIN_CAP = 0x30;          // f32: the frame limiter's cap, in frames per second

struct Filter {
    u32 addr;
    const char* name;
};
// render(this, cDraw*) of the heavy passes (upstream's FILTER_* options, docs/research/screen-filters.md)
constexpr Filter HEAVY_FILTERS[] = {
    {0x002bc258, "bloom"},          // uBloomFilter::render (USA 0x002bc238)
    {0x001b0890, "depth of field"}, // uDOFFilter::render (USA 0x001b0890)
    {0x002bd55c, "bokeh"},          // uBokehFilter::render (USA 0x002bd53c)
    {0x003b082c, "motion blur"},    // uMotionBlurFilter::render (USA 0x003b0804)
    {0x003b2960, "radial blur"},    // uRadialBlurFilter::render, uMhRadialBlurFilter too (USA 0x003b2938)
    {0x002d3188, "multi blur"},     // uMultiBlurFilter::render (USA 0x002d3168)
    {0x0025655c, "haze"},           // uHazeFilter::render, uMhHazeFilter too (USA 0x0025655c)
};

float g_cap = 0;      // 0: the game's own
float g_game_cap = 0; // what the game had there, put back when the cap goes off (0: not read yet)
bool g_skip_filters = false;
FilterCounts g_counts{};

float ReadF32(Memory::MemorySystem& memory, u32 addr) {
    const u32 bits = memory.Read32(addr);
    float value;
    std::memcpy(&value, &bits, sizeof(value));
    return value;
}

void WriteF32(Memory::MemorySystem& memory, u32 addr, float value) {
    u32 bits;
    std::memcpy(&bits, &value, sizeof(bits));
    memory.Write32(addr, bits);
}

/// sMain::updateFrameTiming(this): the frame limiter. The cap goes in before it runs; the game
/// itself never writes it after construction (upstream's research), so its value is kept once.
void FrameTiming(RCtx* ctx, RFunc original) {
    Memory::MemorySystem& memory = Core::System::GetInstance().Memory();
    const u32 cap_addr = ctx->r[0] + SMAIN_CAP;
    const float now = ReadF32(memory, cap_addr);
    if (g_game_cap == 0) {
        g_game_cap = now;
    }
    const float want = g_cap > 0 ? g_cap : g_game_cap;
    if (now != want) {
        WriteF32(memory, cap_addr, want);
    }
    original(ctx);
}

/// render(this, cDraw*) of a heavy pass: skipped, it returns at once, as if its filter weren't there.
void FilterRender(RCtx* ctx, RFunc original) {
    if (g_skip_filters) {
        ++g_counts.skipped;
        rc_hook_return(ctx);
        return;
    }
    ++g_counts.drawn;
    original(ctx);
}

std::string Set(u32 addr, const char* name, RHookFn hook) {
    const bool set = mh4g_set_hook(addr, hook) != 0;
    return fmt::format("hook {} at {:08x}: {}", name, addr, set ? "on" : "NO hook point");
}

} // namespace

std::vector<std::string> Install() {
    g_game_cap = 0;
    g_counts = {};
    std::vector<std::string> log;
    log.push_back(Set(FRAME_TIMING, "sMain::updateFrameTiming", FrameTiming));
    for (const Filter& filter : HEAVY_FILTERS) {
        log.push_back(Set(filter.addr, filter.name, FilterRender));
    }
    return log;
}

void SetFrameCap(float cap) {
    g_cap = cap;
}

float FrameCap() {
    return g_cap;
}

void SetSkipFilters(bool skip) {
    g_skip_filters = skip;
}

bool SkipFilters() {
    return g_skip_filters;
}

FilterCounts TakeFilterCounts() {
    const FilterCounts counts = g_counts;
    g_counts = {};
    return counts;
}

} // namespace MH4G::Hooks
