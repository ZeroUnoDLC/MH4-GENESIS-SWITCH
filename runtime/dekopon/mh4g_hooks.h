// MH4 Genesis S3-06: hooks on the game's own functions, through the hook points the recompiled
// code already has (MH4UltimateDC 68251476's config/hooks.txt, built into the game's C as
// RC_HOOK_POINT). Without a hook a hook point runs the function as it is. See
// docs/research/4u-native.md.
#pragma once

#include <string>
#include <vector>

namespace MH4G::Hooks {

/// Sets the hooks on the code library's hook points (Port::ARM_Recomp::InitStaticCode must have
/// run). Returns one line per hook for the log, saying whether its hook point was found.
std::vector<std::string> Install();

/// The cap of the game's frame limiter (sMain::updateFrameTiming): frames per second of emulated
/// time. 0 leaves the game's own (60.0 since sMhMain's constructor, per upstream's research). The
/// engine counts time in 1/60 s whatever the cap, so gameplay keeps its speed.
void SetFrameCap(float cap);
float FrameCap();

/// Skip the heavy post-processing passes (bloom, depth of field, bokeh, motion blur, radial and
/// multi blur, haze), as upstream's "filters off" does: their render returns at once.
void SetSkipFilters(bool skip);
bool SkipFilters();

/// The heavy passes drawn and skipped since the last call.
struct FilterCounts {
    unsigned drawn;
    unsigned skipped;
};
FilterCounts TakeFilterCounts();

} // namespace MH4G::Hooks
