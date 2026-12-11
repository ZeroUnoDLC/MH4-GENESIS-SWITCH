#!/usr/bin/env bash
# S7-02: the renderer of 4u-native on the PC with a SOFTWARE Vulkan driver (lavapipe, the image's lvp_icd.json), G1 to the title with
# screenshots of the displayed screens, to see that the renderer draws what the game shows before the console does it. Nothing runs
# on hardware. The PC image is the one of tools/s7_g1_pc.sh, and so are its volumes:
#   mh4g-s7pc   the runner build /w/build and the deterministic code library /w/lib/g1-det (made by `s7_g1_pc.sh build` and `lib`)
#   mh4g-s609   the game folder, G1's inputs and the user folder of S6-09b (read-only)
#   mh4g-s7     the prepared tree (read-only; needed for lodepng, which converts the screenshots to PNG)
# The code library is the deterministic one (rc_build_mode 2), so the run is `--deterministic`: the renderer then builds a pipeline
# when a draw asks for it (no background compilation), which is the slowest but the most faithful path. The screenshots are TITLE-DERIVED:
# they stay in the volume and in artifacts/ (private, ignored by Git), never in the repository.
#
#   tools/s7_view_pc.sh probe           # which Vulkan devices the image has (vulkaninfo --summary, ICDs)
#   tools/s7_view_pc.sh run [FRAMES]    # G1 with `--gpu native-display --shots`, one shot every 100 frames; default 1700 frames
#   tools/s7_view_pc.sh png             # the shots as PNG into /out (artifacts/S7-02-20261129/pc-view)
#   OUT=artifacts/S7-02-20261129/pc-view tools/s7_view_pc.sh all
# S7-05: USER_BASE (the user folder copied for the run; default S6-09b's, no save), INPUT_FILE (default G1.txt) and SHOT_EVERY
# (default f100) choose another start. The repository is at /mh4g inside, so a private base in artifacts/ is
# /mh4g/artifacts/<task>/... (read-only), and a script of tools/inputs/ is /mh4g/tools/inputs/<name>.
# S7-05 (0061): SCALE (the renderer's --scale; default none, the runner's 1), EXTRA_ARGS (more runner arguments, e.g.
# "--screens-zero-copy on") and VIEW (the run's folder in the volume, /w/<VIEW>; default view, so two runs can go side by
# side), DUMP_EVERY (--display-dump-every, default 30) and DUMP_KEEP (while it runs, only the dumps presented_<sequence>
# whose sequence is a multiple of DUMP_KEEP are kept: with DUMP_EVERY=1, two runs dump the same frames), STATS_FROM (the
# game frame from which the closing line takes its medians) and MH4N_SCREEN_WAIT (=1: the display waits for the GPU's
# picture of each screen instead of showing the last one again, so that the pictures do not depend on the GPU's timing),
# MH4N_PICA_NATIVE (off: the PICA interpreter only; simple: only the programs of before 0101 (no loops, jumps or calls, only shaders with a
# geometry shader); check: the compiled programs and the interpreter, compared; default on) and
# MH4N_GPU_COUNTERS (=N: every N top-screen VBlanks, 4u-native's renderer logs its frame counters, and it times its parts
# only then: display_mem.cpp) for run and png;
# MH4N_PACING_TRACE (=<file name>, e.g. trace.bin: the runner writes 4u-native's pacing trace into the run's folder, and the
# run stage copies it to /out/<file name>; read it with tools/pacing_report.py) and MH4N_PACING_TRACE_MB (its buffer; default
# 16) for run; MH4N_DRAWS_PER_SUBMIT (S7-05, 0068: the renderer submits its recording every N draws, 16..512; default 256) and
# MH4N_SUBMIT_AT_PASS (=0: the renderer does not hold its submission while the next draws go on in the open pass; with a threshold
# under the draws of one pass, that rule is what keeps the submissions where they were) for run; the three switches that turn
# a CPU optimization of the renderer thread off, for an A/B (S7-05: MH4N_TEX_LOOKUP_MAP=1 the std::map of the texture lookups, 0072;
# MH4N_GX_FAST=0 the old command-list interpreter, 0073; MH4N_INDEX_ONE_PASS=0 the two loops over the index lists, 0074; all on
# by default) for run; and
#   VIEW=a tools/s7_view_pc.sh compare b   # the shots and the composed dumps of /w/a and /w/b of the same name: pixels that
#                                          # differ per file (counts only), into /out/compare-a-b.txt
set -euo pipefail

IMG_PC='opensauce04/azahar-build-environment@sha256:b62af13c7c6bf17bb530aa56ce67458f1cfba44379055865af0d12fbd060e2cd'

if [ -z "${INSIDE:-}" ]; then
    stage=${1:-}
    case "$stage" in
        probe|run|png|compare) ;;
        all) for s in probe run png; do "$0" "$s" "${2:-}"; done; exit 0 ;;
        *) sed -n '2,28p' "$0"; exit 2 ;;
    esac
    out=${OUT:-artifacts/S7-02-20261129/pc-view}
    mkdir -p "$out"
    MSYS_NO_PATHCONV=1 docker run --rm -e INSIDE=1 -e FRAMES="${2:-1700}" -e USER_BASE="${USER_BASE:-/s609/userbase}" \
        -e INPUT_FILE="${INPUT_FILE:-/s609/g1-inputs/G1.txt}" -e SHOT_EVERY="${SHOT_EVERY:-f100}" \
        -e SCALE="${SCALE:-}" -e EXTRA_ARGS="${EXTRA_ARGS:-}" -e VIEW="${VIEW:-view}" -e OTHER="${2:-}" \
        -e DUMP_EVERY="${DUMP_EVERY:-30}" -e DUMP_KEEP="${DUMP_KEEP:-}" -e STATS_FROM="${STATS_FROM:-0}" \
        -e MH4N_SCREEN_WAIT="${MH4N_SCREEN_WAIT:-}" -e MH4N_GPU_COUNTERS="${MH4N_GPU_COUNTERS:-}" \
        -e MH4N_PICA_NATIVE="${MH4N_PICA_NATIVE:-}" -e MH4N_PACING_TRACE="${MH4N_PACING_TRACE:-}" \
        -e MH4N_PACING_TRACE_MB="${MH4N_PACING_TRACE_MB:-}" -e MH4N_DRAWS_PER_SUBMIT="${MH4N_DRAWS_PER_SUBMIT:-}" \
        -e MH4N_SUBMIT_AT_PASS="${MH4N_SUBMIT_AT_PASS:-}" -e MH4N_TEX_LOOKUP_MAP="${MH4N_TEX_LOOKUP_MAP:-}" \
        -e MH4N_GX_FAST="${MH4N_GX_FAST:-}" -e MH4N_INDEX_ONE_PASS="${MH4N_INDEX_ONE_PASS:-}" \
        -e MH4N_CPU_BREAKDOWN="${MH4N_CPU_BREAKDOWN:-}" -e MH4N_VS_MEMO="${MH4N_VS_MEMO:-}" \
        -e MH4N_POLL_CACHE="${MH4N_POLL_CACHE:-}" -e MH4N_FLUSH_SKIP="${MH4N_FLUSH_SKIP:-}" \
        -e MH4N_GPU_PASSES="${MH4N_GPU_PASSES:-}" -e MH4N_AA_QUALITY="${MH4N_AA_QUALITY:-}" \
        -e MH4N_GPU_FRAMES="${MH4N_GPU_FRAMES:-}" -e MH4N_AA="${MH4N_AA:-}"         -e MH4N_PACE_LATE="${MH4N_PACE_LATE:-}" -e MH4N_PACE_SPIN_US="${MH4N_PACE_SPIN_US:-}" -e MH4N_PACE_ROWS="${MH4N_PACE_ROWS:-}" -e MH4N_GPU_WORK="${MH4N_GPU_WORK:-}" \
        -e MH4N_FIXUP_IDENT="${MH4N_FIXUP_IDENT:-}" -e MH4N_FLIP_PER_TRIANGLE="${MH4N_FLIP_PER_TRIANGLE:-}" -e MH4N_FIXUP_ABLATE="${MH4N_FIXUP_ABLATE:-}" \
        -e MH4N_LIGHTING_FIXUP="${MH4N_LIGHTING_FIXUP:-}" -e MH4N_RING_MEMORY="${MH4N_RING_MEMORY:-}" \
        -e MH4N_RING_FLUSH="${MH4N_RING_FLUSH:-}" -e MH4N_RING_FLUSH_CHECK="${MH4N_RING_FLUSH_CHECK:-}" -e MH4N_RING_ISOLATE="${MH4N_RING_ISOLATE:-}" \
        -e MH4N_FIXUP_USED="${MH4N_FIXUP_USED:-}" -e MH4N_UPRIGHT_FAST="${MH4N_UPRIGHT_FAST:-}" \
        -e MH4N_CORE_PROBE="${MH4N_CORE_PROBE:-}" -e MH4N_VTX_PROBE="${MH4N_VTX_PROBE:-}" -e MH4N_DRAW_ABLATE="${MH4N_DRAW_ABLATE:-}" -e MH4N_RECORD_THREAD="${MH4N_RECORD_THREAD:-}" -e MH4N_RECORD_BATCH="${MH4N_RECORD_BATCH:-}" \
        -e MH4N_RECORD_SPIN_US="${MH4N_RECORD_SPIN_US:-}" -e MH4N_SINK_CACHE="${MH4N_SINK_CACHE:-}" -e MH4N_SINK_PLAN="${MH4N_SINK_PLAN:-}" \
        -e MH4N_PREP_PROBE="${MH4N_PREP_PROBE:-}" -e MH4N_CPU_PATH_PROBE="${MH4N_CPU_PATH_PROBE:-}" \
        -e MH4N_PICA_AHEAD="${MH4N_PICA_AHEAD:-}" -e MH4N_PICA_AHEAD_CPU="${MH4N_PICA_AHEAD_CPU:-}" -e MH4N_PICA_AHEAD_SYNC="${MH4N_PICA_AHEAD_SYNC:-}" -e MH4N_PICA_CPUS="${MH4N_PICA_CPUS:-}" -e MH4N_PICA_FRONT_CHECK="${MH4N_PICA_FRONT_CHECK:-}" -e MH4N_PICA_FRONT_CHECK_PARTS="${MH4N_PICA_FRONT_CHECK_PARTS:-}" -e MH4N_SMALL_CUTS="${MH4N_SMALL_CUTS:-}" -e MH4N_TARGET_INDEX="${MH4N_TARGET_INDEX:-}" -e MH4N_READY_KEYS="${MH4N_READY_KEYS:-}" -e MH4N_READY_KEYS_CHECK="${MH4N_READY_KEYS_CHECK:-}" -e MH4N_VC_PAGES="${MH4N_VC_PAGES:-}" -e MH4N_GS_SYNC_MASK="${MH4N_GS_SYNC_MASK:-}" -e MH4N_BATCH_SERIALS="${MH4N_BATCH_SERIALS:-}" -e MH4N_FAST_THREAD="${MH4N_FAST_THREAD:-}" -e MH4N_PREPARED_FAST="${MH4N_PREPARED_FAST:-}" -e MH4N_TOUCHED_MARKS="${MH4N_TOUCHED_MARKS:-}" -e MH4N_RECENT_SAMPLERS="${MH4N_RECENT_SAMPLERS:-}" -e MH4N_TEXTURE_WORK_TIMER="${MH4N_TEXTURE_WORK_TIMER:-}" -e MH4N_IMAGE_COMPUTE="${MH4N_IMAGE_COMPUTE:-}" -e MH4N_RENDER2="${MH4N_RENDER2:-}" -e MH4N_PIPELINE_WAIT="${MH4N_PIPELINE_WAIT:-}" \
        -e MH4N_PICA_CHUNK="${MH4N_PICA_CHUNK:-}" -e MH4N_PICA_PLACE="${MH4N_PICA_PLACE:-}" -e MH4N_SAMPLER="${MH4N_SAMPLER:-}" -e MH4N_SAMPLER_THREADS="${MH4N_SAMPLER_THREADS:-}" -e MH4N_SAMPLER_WINDOW="${MH4N_SAMPLER_WINDOW:-}" \
        -e MH4N_HEAP_INFO="${MH4N_HEAP_INFO:-}" -e MH4N_HEAP_LOCK_PROBE="${MH4N_HEAP_LOCK_PROBE:-}" -e MH4N_SAMPLER_DEPTH="${MH4N_SAMPLER_DEPTH:-}" -e MH4N_SAMPLER_BIN="${MH4N_SAMPLER_BIN:-}" -e MH4N_ALLOC_PROBE="${MH4N_ALLOC_PROBE:-}" -e MH4N_ALLOC_TRACE="${MH4N_ALLOC_TRACE:-}" -e MH4N_ALLOC_WINDOW="${MH4N_ALLOC_WINDOW:-}" -e MH4N_COUNTER_CUTS="${MH4N_COUNTER_CUTS:-}" -e MH4N_ALLOC_CUTS="${MH4N_ALLOC_CUTS:-}" -e MH4N_ALLOC_HIST="${MH4N_ALLOC_HIST:-}" -e MH4N_ALLOC_POOL="${MH4N_ALLOC_POOL:-}" -e MH4N_BREAKDOWN_LIGHT="${MH4N_BREAKDOWN_LIGHT:-}" \
        -e MH4N_GPU_TARGETS="${MH4N_GPU_TARGETS:-}" -e MH4N_SHADER_STATS="${MH4N_SHADER_STATS:-}" -e MH4N_MEM_TYPES="${MH4N_MEM_TYPES:-}" -e MH4N_TEV_ROUND="${MH4N_TEV_ROUND:-}" \
        -e MH4N_TOUCH_SCRIPT="${MH4N_TOUCH_SCRIPT:-}" -e MH4N_TOP_MINIMAP="${MH4N_TOP_MINIMAP:-}" -e MH4N_PANEL_TRACE="${MH4N_PANEL_TRACE:-}" \
        -e NVK_DEBUG="${NVK_DEBUG:-}" -e NVK_SUBTILING_KNOB="${NVK_SUBTILING_KNOB:-}" \
        -e MH4U_SINGLE_SCREEN="${MH4U_SINGLE_SCREEN:-}" -e MH4N_ONESCREEN_TRACE="${MH4N_ONESCREEN_TRACE:-}" \
        -e MH4N_ONESCREEN_NO_CUT="${MH4N_ONESCREEN_NO_CUT:-}" -e MH4U_WIDESCREEN="${MH4U_WIDESCREEN:-}" \
        -e MH4U_WIDE_RENDER="${MH4U_WIDE_RENDER:-}" -e MH4U_HUD_EDGES="${MH4U_HUD_EDGES:-}" \
        -v mh4g-s7pc:/w -v mh4g-s7:/s7:ro -v mh4g-s609:/s609:ro \
        -v "$PWD":/mh4g:ro -v "$PWD/$out":/out "$IMG_PC" bash /mh4g/tools/s7_view_pc.sh "$stage"
    exit 0
fi

W=/w
RUNNER=$W/build/bin/mh4u_native_runner
export PATH=/usr/lib/llvm-19/bin:$PATH
export TZ=UTC0
# lavapipe only: the image carries the ICDs of real drivers too, none of which has a device here
export VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json
export MH4N_VULKAN_DEVICE=llvmpipe

stage_probe() {
    ls -l /usr/share/vulkan/icd.d/ | sed 's/^/icd.d: /'
    if command -v vulkaninfo > /dev/null; then vulkaninfo --summary 2>&1 | grep -E "deviceName|driverName|apiVersion|deviceType" | sed 's/^/vulkaninfo: /' | head -12
    else echo "vulkaninfo: not installed"; fi
}

# DUMP_KEEP: the composed dumps whose sequence is not a multiple of it go
prune_dumps() {
    [ -n "${DUMP_KEEP:-}" ] || return 0
    local f s
    for f in "$1"/presented_*.ppm; do
        [ -f "$f" ] || continue
        s=${f##*_}; s=${s%.ppm}
        [ $((s % DUMP_KEEP)) -eq 0 ] || rm -f "$f"
    done
}

stage_run() {
    [ -x "$RUNNER" ] && [ -f "$W/lib/g1-det/g1-det.so" ] || { echo "run: build the runner and the library first (tools/s7_g1_pc.sh build, lib)" >&2; exit 2; }
    local d=$W/${VIEW:-view} user=$W/${VIEW:-view}-user
    rm -rf "$d" "$user"; mkdir -p "$d/shots" "$d/pipelines" "$d/display"
    cp -a "${USER_BASE:-/s609/userbase}" "$user"
    local t0=$SECONDS rc extra=()
    [ -n "${SCALE:-}" ] && extra+=(--scale "$SCALE")
    # (word-split on purpose: EXTRA_ARGS holds plain option words)
    # shellcheck disable=SC2206
    [ -n "${EXTRA_ARGS:-}" ] && extra+=($EXTRA_ARGS)
    echo "view run: ${VIEW:-view}, frames ${FRAMES:-1700}, extra arguments: ${extra[*]:-none}"
    # the pacing trace: a file name from the host side becomes a file in the run's folder (copied to /out below)
    local trace_name=${MH4N_PACING_TRACE:-}
    if [ -n "$trace_name" ]; then export MH4N_PACING_TRACE="$d/$(basename "$trace_name")"; else unset MH4N_PACING_TRACE; fi
    [ -n "${MH4N_PACING_TRACE_MB:-}" ] || unset MH4N_PACING_TRACE_MB
    # not asked for: not set inside either (the default threshold, and no log line)
    [ -n "${MH4N_DRAWS_PER_SUBMIT:-}" ] || unset MH4N_DRAWS_PER_SUBMIT
    [ -n "${MH4N_SUBMIT_AT_PASS:-}" ] || unset MH4N_SUBMIT_AT_PASS
    # S7-05 (0072, 0073, 0074): the three switches that turn a CPU optimization of the renderer thread off (MH4N_TEX_LOOKUP_MAP=1,
    # MH4N_GX_FAST=0, MH4N_INDEX_ONE_PASS=0); not asked for: not set inside, so the defaults (all on) stand
    [ -n "${MH4N_TEX_LOOKUP_MAP:-}" ] || unset MH4N_TEX_LOOKUP_MAP
    [ -n "${MH4N_GX_FAST:-}" ] || unset MH4N_GX_FAST
    [ -n "${MH4N_INDEX_ONE_PASS:-}" ] || unset MH4N_INDEX_ONE_PASS
    # S7-07 (0100, 0102): MH4N_CPU_BREAKDOWN=<VBlanks> (the renderer thread's time, three log lines a window) and MH4N_VS_MEMO (0: the vertex shader
    # config and the pipeline key built at every draw as before; check: both ways, compared); not asked for: not set inside (the defaults stand)
    [ -n "${MH4N_CPU_BREAKDOWN:-}" ] || unset MH4N_CPU_BREAKDOWN
    [ -n "${MH4N_VS_MEMO:-}" ] || unset MH4N_VS_MEMO
    # S7-07 (0104, 0105, 0106, 0107): MH4N_POLL_CACHE=0 (the GPU's progress asked of the device at every place, as before), MH4N_FLUSH_SKIP=0 (the flush
    # of coherent memory asked of the allocator as before), MH4N_GPU_PASSES=<transfers> (the GPU's time by pass, one line a window) and MH4N_AA_QUALITY
    # (0: the light edge-AA preset; 1, 2, 3); not asked for: not set inside (the defaults stand)
    [ -n "${MH4N_POLL_CACHE:-}" ] || unset MH4N_POLL_CACHE
    [ -n "${MH4N_FLUSH_SKIP:-}" ] || unset MH4N_FLUSH_SKIP
    [ -n "${MH4N_GPU_PASSES:-}" ] || unset MH4N_GPU_PASSES
    [ -n "${MH4N_AA_QUALITY:-}" ] || unset MH4N_AA_QUALITY
    # S7-07: MH4N_GPU_FRAMES=<n>|auto (the GPU frames in flight; 4u-native's, default 2) and MH4N_AA=0 (no edge AA); not asked for: not set inside
    # (the defaults stand)
    [ -n "${MH4N_GPU_FRAMES:-}" ] || unset MH4N_GPU_FRAMES
    [ -n "${MH4N_AA:-}" ] || unset MH4N_AA
    # S7-07 (0113, 0114): MH4N_PACE_LATE=1 (the wait for the frames in flight at the next submission, not at the screen transfer), MH4N_PACE_SPIN_US=<n>
    # (ask the device for the GPU's progress for up to n us before the blocking wait) and MH4N_PACE_ROWS=<n> (the waits of a window the `breakdown pacing`
    # lines list one by one; 6 unless set); not asked for: not set inside (the defaults stand)
    [ -n "${MH4N_PACE_LATE:-}" ] || unset MH4N_PACE_LATE
    [ -n "${MH4N_PACE_SPIN_US:-}" ] || unset MH4N_PACE_SPIN_US
    [ -n "${MH4N_PACE_ROWS:-}" ] || unset MH4N_PACE_ROWS
    # S7-07 (0115): MH4N_GPU_WORK=<transfers> (the GPU's work by kind over every submission, one line a window); not asked for: not set inside
    [ -n "${MH4N_GPU_WORK:-}" ] || unset MH4N_GPU_WORK
    # S7-07 (0116): MH4N_FIXUP_IDENT=1 (with MH4N_GPU_WORK: whether the fix-up's jobs repeat an earlier one), MH4N_FLIP_PER_TRIANGLE=1 (the flip pass runs one invocation
    # a triangle) and MH4N_FIXUP_ABLATE=q|f|qf|all (a MEASUREMENT that leaves work out of the passes: the image is wrong); with MH4N_LIGHTING_FIXUP=gs|vs|off
    # and MH4N_RING_MEMORY=host (existing switches of the renderer: the fix-up in a geometry stage; the rings in the host's cached memory); not asked for:
    # not set inside (the defaults stand)
    [ -n "${MH4N_FIXUP_IDENT:-}" ] || unset MH4N_FIXUP_IDENT
    [ -n "${MH4N_FLIP_PER_TRIANGLE:-}" ] || unset MH4N_FLIP_PER_TRIANGLE
    [ -n "${MH4N_FIXUP_ABLATE:-}" ] || unset MH4N_FIXUP_ABLATE
    [ -n "${MH4N_LIGHTING_FIXUP:-}" ] || unset MH4N_LIGHTING_FIXUP
    [ -n "${MH4N_RING_MEMORY:-}" ] || unset MH4N_RING_MEMORY
    # S7-07 (0119-0121): the rings' policy (MH4N_RING_MEMORY=device|host: host is the default on Horizon, device elsewhere; MH4N_RING_FLUSH=each: a flush at each write,
    # not one at each submission; MH4N_RING_ISOLATE=0|1: the GPU's output on lines of its own, automatic when the memory is not coherent; MH4N_RING_FLUSH_CHECK=1: the
    # checker; MH4N_FLUSH_SKIP=0 makes lavapipe's coherent memory take the flushes, to count them), the probe's index walk (MH4N_FIXUP_USED=1, or MH4N_FIXUP_IDENT=1) and the
    # upright pass's shader made for the transfer's formats (on since 0122; MH4N_UPRIGHT_FAST=0 turns it off); not asked for: not set inside (the defaults stand)
    [ -n "${MH4N_RING_FLUSH:-}" ] || unset MH4N_RING_FLUSH
    [ -n "${MH4N_RING_FLUSH_CHECK:-}" ] || unset MH4N_RING_FLUSH_CHECK
    [ -n "${MH4N_RING_ISOLATE:-}" ] || unset MH4N_RING_ISOLATE
    [ -n "${MH4N_FIXUP_USED:-}" ] || unset MH4N_FIXUP_USED
    [ -n "${MH4N_UPRIGHT_FAST:-}" ] || unset MH4N_UPRIGHT_FAST
    # S7-07 (0122-0124): the upright pass's specialised shader is ON by default (MH4N_UPRIGHT_FAST=0 goes back to the generic one); MH4N_CORE_PROBE=<vblanks> (the threads' map
    # and each core's load, one line a window) and MH4N_VTX_PROBE=1 (the vtx section's laps and counts, in the counters lines: with MH4N_GPU_COUNTERS=<n>); not asked for:
    # not set inside (off)
    [ -n "${MH4N_CORE_PROBE:-}" ] || unset MH4N_CORE_PROBE
    [ -n "${MH4N_VTX_PROBE:-}" ] || unset MH4N_VTX_PROBE
    # S7-07 (0125): MH4N_DRAW_ABLATE=1 leaves the recording of every draw out (a MEASUREMENT: the image is wrong); not asked for: not set inside
    [ -n "${MH4N_DRAW_ABLATE:-}" ] || unset MH4N_DRAW_ABLATE
    # S7-07 (0126): MH4N_RECORD_THREAD=1 or =<first>-<last> (a second thread records the draws; off by default); not asked for: not set inside
    [ -n "${MH4N_RECORD_THREAD:-}" ] || unset MH4N_RECORD_THREAD
    [ -n "${MH4N_RECORD_BATCH:-}" ] || unset MH4N_RECORD_BATCH
    # S7-07 (0130-0134): the recording thread is ON by default on the console and OFF on the PC (MH4N_RECORD_THREAD=1 turns it on here, =0 off there);
    # MH4N_RECORD_SPIN_US (how long its queue spins before it parks); MH4N_SINK_CACHE and MH4N_SINK_PLAN (the CPU path's output vertices, on by default: =0 off,
    # =alt:<game frames> alternates); MH4N_PREP_PROBE=1 (waits for the recording thread by section) and MH4N_CPU_PATH_PROBE=1 (the CPU path by reason and program):
    # not asked for: not set inside
    [ -n "${MH4N_RECORD_SPIN_US:-}" ] || unset MH4N_RECORD_SPIN_US
    [ -n "${MH4N_SINK_CACHE:-}" ] || unset MH4N_SINK_CACHE
    [ -n "${MH4N_SINK_PLAN:-}" ] || unset MH4N_SINK_PLAN
    [ -n "${MH4N_PREP_PROBE:-}" ] || unset MH4N_PREP_PROBE
    [ -n "${MH4N_CPU_PATH_PROBE:-}" ] || unset MH4N_CPU_PATH_PROBE
    # S7-07 (0135-0142): the PICA front (MH4N_PICA_AHEAD=1 decodes the command lists ahead on a thread of its own, off by default; needs --render-thread on; MH4N_PICA_AHEAD_CPU=0 keeps
    # the CPU path on the renderer; MH4N_PICA_AHEAD_SYNC=1 the test mode of the runner without the queue; MH4N_PICA_FRONT_CHECK=<file> the per-draw log of the front's check, with
    # MH4N_PICA_FRONT_CHECK_PARTS=1 each part of the state's hash) and the small cuts (MH4N_SMALL_CUTS=0|alt:<frames> all together; each cut's own switch: =0 off); not asked for: not set inside
    [ -n "${MH4N_PICA_AHEAD:-}" ] || unset MH4N_PICA_AHEAD
    [ -n "${MH4N_PICA_AHEAD_CPU:-}" ] || unset MH4N_PICA_AHEAD_CPU
    [ -n "${MH4N_PICA_AHEAD_SYNC:-}" ] || unset MH4N_PICA_AHEAD_SYNC
    [ -n "${MH4N_PICA_CPUS:-}" ] || unset MH4N_PICA_CPUS
    # S7-07 (0144-0149, block 12): MH4N_PICA_CHUNK=<draws>|alt:<frames>[:<draws>] (the front's outcome in chunks; 0 the whole command), MH4N_PICA_PLACE=off|prio|pin|both|alt:<frames>:<mode> and
    # MH4N_SAMPLER=<hz> (+ _THREADS, _WINDOW): the last two are no-ops on the PC (one log line each)
    [ -n "${MH4N_PICA_CHUNK:-}" ] || unset MH4N_PICA_CHUNK
    [ -n "${MH4N_PICA_PLACE:-}" ] || unset MH4N_PICA_PLACE
    [ -n "${MH4N_SAMPLER:-}" ] || unset MH4N_SAMPLER
    [ -n "${MH4N_SAMPLER_THREADS:-}" ] || unset MH4N_SAMPLER_THREADS
    [ -n "${MH4N_SAMPLER_WINDOW:-}" ] || unset MH4N_SAMPLER_WINDOW
    # S7-07 (block 13): MH4N_HEAP_INFO=walk|cheap|alt:<frames>, MH4N_HEAP_LOCK_PROBE=1, MH4N_SAMPLER_DEPTH=<frames>, MH4N_SAMPLER_BIN=4|16, MH4N_ALLOC_PROBE=1, MH4N_ALLOC_TRACE=<sites> (PC), MH4N_ALLOC_CUTS=1|0|alt:<frames>
    [ -n "${MH4N_HEAP_INFO:-}" ] || unset MH4N_HEAP_INFO
    [ -n "${MH4N_HEAP_LOCK_PROBE:-}" ] || unset MH4N_HEAP_LOCK_PROBE
    [ -n "${MH4N_SAMPLER_DEPTH:-}" ] || unset MH4N_SAMPLER_DEPTH
    [ -n "${MH4N_SAMPLER_BIN:-}" ] || unset MH4N_SAMPLER_BIN
    [ -n "${MH4N_ALLOC_PROBE:-}" ] || unset MH4N_ALLOC_PROBE
    [ -n "${MH4N_ALLOC_TRACE:-}" ] || unset MH4N_ALLOC_TRACE
    [ -n "${MH4N_ALLOC_WINDOW:-}" ] || unset MH4N_ALLOC_WINDOW
    [ -n "${MH4N_COUNTER_CUTS:-}" ] || unset MH4N_COUNTER_CUTS
    [ -n "${MH4N_ALLOC_CUTS:-}" ] || unset MH4N_ALLOC_CUTS
    # S7-07 (block 14): MH4N_ALLOC_HIST=1 (PC), MH4N_ALLOC_POOL=0|<threads>|alt:<frames>[:<threads>], MH4N_BREAKDOWN_LIGHT=0|1
    [ -n "${MH4N_ALLOC_HIST:-}" ] || unset MH4N_ALLOC_HIST
    [ -n "${MH4N_ALLOC_POOL:-}" ] || unset MH4N_ALLOC_POOL
    [ -n "${MH4N_BREAKDOWN_LIGHT:-}" ] || unset MH4N_BREAKDOWN_LIGHT
    # S7-07 (block 15): MH4N_GPU_TARGETS=<VBlanks>, MH4N_SHADER_STATS=1|<n>, MH4N_MEM_TYPES=1|<n>, MH4N_TEV_ROUND=1|0|alt:<frames>; NVK_DEBUG / NVK_SUBTILING_KNOB (NVK reads them at its instance: the PC image's lavapipe ignores them)
    # S7-08: MH4N_TOUCH_SCRIPT="f1500:corner;f1700:hidden;f1900:toggle" (the touch screen's changes by game frame, as R3 makes them), MH4N_TOP_MINIMAP=auto|on|off, MH4N_PANEL_TRACE=1
    for v in MH4N_TOUCH_SCRIPT MH4N_TOP_MINIMAP MH4N_PANEL_TRACE; do [ -n "${!v:-}" ] || unset "$v"; done
    for v in MH4N_GPU_TARGETS MH4N_SHADER_STATS MH4N_MEM_TYPES MH4N_TEV_ROUND NVK_DEBUG NVK_SUBTILING_KNOB; do [ -n "${!v:-}" ] || unset "$v"; done
    [ -n "${MH4N_PICA_FRONT_CHECK:-}" ] || unset MH4N_PICA_FRONT_CHECK
    [ -n "${MH4N_PICA_FRONT_CHECK_PARTS:-}" ] || unset MH4N_PICA_FRONT_CHECK_PARTS
    [ -n "${MH4N_SMALL_CUTS:-}" ] || unset MH4N_SMALL_CUTS
    [ -n "${MH4N_TARGET_INDEX:-}" ] || unset MH4N_TARGET_INDEX
    [ -n "${MH4N_READY_KEYS:-}" ] || unset MH4N_READY_KEYS
    [ -n "${MH4N_READY_KEYS_CHECK:-}" ] || unset MH4N_READY_KEYS_CHECK
    [ -n "${MH4N_VC_PAGES:-}" ] || unset MH4N_VC_PAGES
    [ -n "${MH4N_GS_SYNC_MASK:-}" ] || unset MH4N_GS_SYNC_MASK
    [ -n "${MH4N_BATCH_SERIALS:-}" ] || unset MH4N_BATCH_SERIALS
    [ -n "${MH4N_FAST_THREAD:-}" ] || unset MH4N_FAST_THREAD
    [ -n "${MH4N_PREPARED_FAST:-}" ] || unset MH4N_PREPARED_FAST
    [ -n "${MH4N_TOUCHED_MARKS:-}" ] || unset MH4N_TOUCHED_MARKS
    [ -n "${MH4N_RECENT_SAMPLERS:-}" ] || unset MH4N_RECENT_SAMPLERS
    [ -n "${MH4N_TEXTURE_WORK_TIMER:-}" ] || unset MH4N_TEXTURE_WORK_TIMER
    [ -n "${MH4N_IMAGE_COMPUTE:-}" ] || unset MH4N_IMAGE_COMPUTE
    [ -n "${MH4N_RENDER2:-}" ] || unset MH4N_RENDER2
    [ -n "${MH4N_PIPELINE_WAIT:-}" ] || unset MH4N_PIPELINE_WAIT
    # S7-06a: the port's one-screen mode (4u-native's single_screen; MH4U_SINGLE_SCREEN=1|on|off) and its two debug switches
    # (MH4N_ONESCREEN_TRACE=1, MH4N_ONESCREEN_NO_CUT=1); not asked for: not set inside, so the port's own default (off) stands
    [ -n "${MH4U_SINGLE_SCREEN:-}" ] || unset MH4U_SINGLE_SCREEN
    [ -n "${MH4N_ONESCREEN_TRACE:-}" ] || unset MH4N_ONESCREEN_TRACE
    [ -n "${MH4N_ONESCREEN_NO_CUT:-}" ] || unset MH4N_ONESCREEN_NO_CUT
    # S7-06b: 4u-native's widescreen options (the hooks read MH4U_WIDESCREEN=16:9, MH4U_WIDE_RENDER=1, MH4U_HUD_EDGES=1 at Install);
    # not asked for: not set inside. On the console the same come from `--env MH4U_...` of the entry (0082), which this run does not
    # exercise: the PC runner has no --env.
    [ -n "${MH4U_WIDESCREEN:-}" ] || unset MH4U_WIDESCREEN
    [ -n "${MH4U_WIDE_RENDER:-}" ] || unset MH4U_WIDE_RENDER
    [ -n "${MH4U_HUD_EDGES:-}" ] || unset MH4U_HUD_EDGES
    # The runner does not exit by itself on this image once the renderer has run: its last line ("N keys known", the pipeline cache's)
    # comes out, then the process hangs in its static destructors (observed in a runner with no --display too, and with
    # MH4N_DECODE_THREADS=0 it exits in 15 s: the pool's detached decode threads, gpu/texture/decode.cpp, wait for work for ever, which
    # glibc's condition variable destroy waits for). The PC build is not what the console runs (newlib's does not wait). So: wait for
    # that last line, give it 20 s, and end the process.
    "$RUNNER" /s609/game --code "$W/lib/g1-det/g1-det.so" --user "$user" --frames "${FRAMES:-1700}" \
        --input-file "${INPUT_FILE:-/s609/g1-inputs/G1.txt}" --observable /s609/g1-inputs/observable.txt --deterministic \
        --gpu native-display --shots "$d/shots" --shot-every "${SHOT_EVERY:-f100}" --pipeline-dir "$d/pipelines" \
        --display --display-dump "$d/display" --display-dump-every "${DUMP_EVERY:-30}" "${extra[@]}" > "$d/stdout.txt" 2> "$d/stderr.txt" &
    local pid=$! killed=no
    while kill -0 "$pid" 2> /dev/null; do
        if grep -q "keys known" "$d/stderr.txt" 2> /dev/null; then
            sleep 20
            if kill -0 "$pid" 2> /dev/null; then kill -9 "$pid"; killed=yes; fi
            break
        fi
        if [ $((SECONDS - t0)) -gt 10800 ]; then kill -9 "$pid"; killed=timeout; break; fi
        prune_dumps "$d/display"
        sleep 5
    done
    set +e
    wait "$pid"; rc=$?
    set -e
    [ "$killed" = no ] || echo "view run: the process was ended by the script ($killed) after its last line; exit status below is the kill's"
    echo "view run: exit=$rc time=$((SECONDS - t0))s frames=${FRAMES:-1700}; $(ls "$d/shots" | grep -c '_top.ppm') top shots, $(ls "$d/shots" | grep -c '_bottom.ppm') bottom shots"
    grep -E "device:|Vulkan|pipeline check|the renderer|screens|shot" "$d/stderr.txt" "$d/stdout.txt" | head -20 | cut -c1-220 || true
    tail -3 "$d/stderr.txt" | cut -c1-220
    prune_dumps "$d/display"
    if [ -n "$trace_name" ]; then
        cp "$MH4N_PACING_TRACE" "/out/$(basename "$trace_name")" &&
            echo "view run: pacing trace $(stat -c %s "$MH4N_PACING_TRACE") bytes to /out/$(basename "$trace_name")"
    fi
    # the stats line of each second (horizon_display): medians of the game's frames a second and of the GPU's time a frame,
    # over the seconds from game frame STATS_FROM on (default 0)
    local fps gpu
    fps=$(awk -v from="${STATS_FROM:-0}" '/^view: t=/ && $6 + 0 >= from { s = $8; sub(/\/s\),?/, "", s); print s }' "$d/stdout.txt" |
        sort -n | awk '{a[NR]=$1} END {print a[int((NR+1)/2)]}')
    gpu=$(awk -v from="${STATS_FROM:-0}" '/^view: t=/ && $6 + 0 >= from { for (i = 1; i < NF; ++i) if ($i == "GPU" && $(i + 2) == "ms/frame,") print $(i + 1) }' \
        "$d/stdout.txt" | sort -n | awk '{a[NR]=$1} END {print a[int((NR+1)/2)]}')
    echo "view run: medians from game frame ${STATS_FROM:-0}: ${fps:-?} game frames/s, GPU ${gpu:-?} ms/frame; $(grep "view: end" "$d/stdout.txt" | cut -c1-110)"
}

# S7-05: the files of two runs (/w/$VIEW and /w/$OTHER) with the same name, pixel by pixel: per file the pixels that differ
# and the largest difference of a channel; the files only one run has are counted. A C++ tool built here (no python).
stage_compare() {
    local a=$W/${VIEW:-view} b=$W/${OTHER:-}
    [ -n "${OTHER:-}" ] && [ -d "$a" ] && [ -d "$b" ] || { echo "compare: VIEW=a tools/s7_view_pc.sh compare b (two runs)" >&2; exit 2; }
    cat > "$W/ppmdiff.cpp" <<'EOF'
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <vector>
// ppmdiff A B: "<pixels that differ> <largest channel difference> <pixels> <box>" (box: x0,y0-x1,y1 of the pixels that
// differ, or -), or "size" / "read" when they cannot be compared
static bool Read(const char* path, unsigned& w, unsigned& h, std::vector<unsigned char>& rgb) {
    FILE* f = std::fopen(path, "rb");
    if (!f) return false;
    unsigned maxv = 0;
    const bool ok = std::fscanf(f, "P6 %u %u %u", &w, &h, &maxv) == 3 && std::fgetc(f) != EOF;
    rgb.resize(size_t{w} * h * 3);
    const bool all = ok && std::fread(rgb.data(), 1, rgb.size(), f) == rgb.size();
    std::fclose(f);
    return all;
}
int main(int argc, char** argv) {
    if (argc != 3) return 2;
    unsigned aw = 0, ah = 0, bw = 0, bh = 0;
    std::vector<unsigned char> a, b;
    if (!Read(argv[1], aw, ah, a) || !Read(argv[2], bw, bh, b)) { std::printf("read\n"); return 1; }
    if (aw != bw || ah != bh) { std::printf("size\n"); return 1; }
    size_t differ = 0;
    unsigned x0 = aw, y0 = ah, x1 = 0, y1 = 0;
    int most = 0;
    for (size_t i = 0; i < size_t{aw} * ah; ++i) {
        int d = 0;
        for (int c = 0; c < 3; ++c) d = std::max(d, std::abs(int(a[3 * i + c]) - int(b[3 * i + c])));
        differ += d != 0;
        if (d != 0) {
            const unsigned x = unsigned(i % aw), y = unsigned(i / aw);
            x0 = std::min(x0, x), y0 = std::min(y0, y), x1 = std::max(x1, x), y1 = std::max(y1, y);
        }
        most = std::max(most, d);
    }
    if (differ != 0) std::printf("%zu %d %zu %u,%u-%u,%u\n", differ, most, size_t{aw} * ah, x0, y0, x1, y1);
    else std::printf("0 0 %zu -\n", size_t{aw} * ah);
    return 0;
}
EOF
    clang++ -O2 -std=c++17 "$W/ppmdiff.cpp" -o "$W/ppmdiff"
    local report=/out/compare-${VIEW:-view}-$OTHER.txt kind f name same=0 differ=0 only=0
    : > "$report"
    for kind in shots display; do
        for f in "$a/$kind"/*.ppm; do
            [ -f "$f" ] || continue
            name=$(basename "$f")
            if [ ! -f "$b/$kind/$name" ]; then only=$((only + 1)); continue; fi
            read -r n most px box <<< "$("$W/ppmdiff" "$f" "$b/$kind/$name" || true)"
            if [ "$n" = 0 ]; then same=$((same + 1)); else differ=$((differ + 1)); fi
            echo "$kind/$name ${n:-?} ${most:-?} ${px:-?} ${box:--}" >> "$report"
        done
    done
    echo "compare ${VIEW:-view} $OTHER: $same files the same, $differ differ, $only only in ${VIEW:-view} (per file: name, pixels that differ, largest channel difference, pixels, their box)"
    grep -v " 0 0 " "$report" | head -40 || true
}

# the PPM shots to PNG with the tree's own lodepng (no python or imagemagick in the image)
stage_png() {
    local v=$W/${VIEW:-view}
    local d=$v/shots t=/s7/mh4n-src/native/third_party/png
    [ -d "$d" ] || { echo "png: run first" >&2; exit 2; }
    cat > "$W/ppm2png.cpp" <<'EOF'
#include <cstdio>
#include <string>
#include <vector>
#include "lodepng.h"
int main(int argc, char** argv) {
    for (int i = 1; i + 1 < argc; i += 2) {
        FILE* f = std::fopen(argv[i], "rb");
        if (!f) return 1;
        unsigned w = 0, h = 0, maxv = 0;
        if (std::fscanf(f, "P6 %u %u %u", &w, &h, &maxv) != 3) return 2;
        std::fgetc(f);
        std::vector<unsigned char> rgb(size_t{w} * h * 3);
        if (std::fread(rgb.data(), 1, rgb.size(), f) != rgb.size()) return 3;
        std::fclose(f);
        if (lodepng::encode(argv[i + 1], rgb, w, h, LCT_RGB, 8)) return 4;
    }
    return 0;
}
EOF
    clang++ -O1 -std=c++17 -I"$t" "$W/ppm2png.cpp" "$t/lodepng.cpp" -o "$W/ppm2png"
    mkdir -p /out/shots /out/display
    local f n=0
    for f in "$d"/*.ppm; do
        "$W/ppm2png" "$f" "/out/shots/$(basename "$f" .ppm).png"
        n=$((n + 1))
    done
    # what the presenter composed (1280x720, the layout of the panel), from --display-dump
    for f in "$v"/display/*.ppm; do
        [ -f "$f" ] || continue
        "$W/ppm2png" "$f" "/out/display/$(basename "$f" .ppm).png"
        n=$((n + 1))
    done
    cp "$v/stderr.txt" /out/stderr.txt 2>/dev/null || true
    cp "$v/stdout.txt" /out/stdout.txt 2>/dev/null || true
    (cd /out && sha256sum shots/*.png display/*.png > SHA256SUMS)
    echo "png: $n shots to /out/shots"
}

case "${1:-}" in
    probe) stage_probe ;;
    run) stage_run ;;
    png) stage_png ;;
    compare) stage_compare ;;
esac
