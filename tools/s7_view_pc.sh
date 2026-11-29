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
set -euo pipefail

IMG_PC='opensauce04/azahar-build-environment@sha256:b62af13c7c6bf17bb530aa56ce67458f1cfba44379055865af0d12fbd060e2cd'

if [ -z "${INSIDE:-}" ]; then
    stage=${1:-}
    case "$stage" in
        probe|run|png) ;;
        all) for s in probe run png; do "$0" "$s" "${2:-}"; done; exit 0 ;;
        *) sed -n '2,19p' "$0"; exit 2 ;;
    esac
    out=${OUT:-artifacts/S7-02-20261129/pc-view}
    mkdir -p "$out"
    MSYS_NO_PATHCONV=1 docker run --rm -e INSIDE=1 -e FRAMES="${2:-1700}" -e USER_BASE="${USER_BASE:-/s609/userbase}" \
        -e INPUT_FILE="${INPUT_FILE:-/s609/g1-inputs/G1.txt}" -e SHOT_EVERY="${SHOT_EVERY:-f100}" \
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

stage_run() {
    [ -x "$RUNNER" ] && [ -f "$W/lib/g1-det/g1-det.so" ] || { echo "run: build the runner and the library first (tools/s7_g1_pc.sh build, lib)" >&2; exit 2; }
    local d=$W/view
    rm -rf "$d" "$W/view-user"; mkdir -p "$d/shots" "$d/pipelines" "$d/display"
    cp -a "${USER_BASE:-/s609/userbase}" "$W/view-user"
    local t0=$SECONDS rc
    # The runner does not exit by itself on this image once the renderer has run: its last line ("N keys known", the pipeline cache's)
    # comes out, then the process hangs in its static destructors (observed in a runner with no --display too, and with
    # MH4N_DECODE_THREADS=0 it exits in 15 s: the pool's detached decode threads, gpu/texture/decode.cpp, wait for work for ever, which
    # glibc's condition variable destroy waits for). The PC build is not what the console runs (newlib's does not wait). So: wait for
    # that last line, give it 20 s, and end the process.
    "$RUNNER" /s609/game --code "$W/lib/g1-det/g1-det.so" --user "$W/view-user" --frames "${FRAMES:-1700}" \
        --input-file "${INPUT_FILE:-/s609/g1-inputs/G1.txt}" --observable /s609/g1-inputs/observable.txt --deterministic \
        --gpu native-display --shots "$d/shots" --shot-every "${SHOT_EVERY:-f100}" --pipeline-dir "$d/pipelines" \
        --display --display-dump "$d/display" --display-dump-every 30 > "$d/stdout.txt" 2> "$d/stderr.txt" &
    local pid=$! killed=no
    while kill -0 "$pid" 2> /dev/null; do
        if grep -q "keys known" "$d/stderr.txt" 2> /dev/null; then
            sleep 20
            if kill -0 "$pid" 2> /dev/null; then kill -9 "$pid"; killed=yes; fi
            break
        fi
        if [ $((SECONDS - t0)) -gt 10800 ]; then kill -9 "$pid"; killed=timeout; break; fi
        sleep 5
    done
    set +e
    wait "$pid"; rc=$?
    set -e
    [ "$killed" = no ] || echo "view run: the process was ended by the script ($killed) after its last line; exit status below is the kill's"
    echo "view run: exit=$rc time=$((SECONDS - t0))s frames=${FRAMES:-1700}; $(ls "$d/shots" | grep -c '_top.ppm') top shots, $(ls "$d/shots" | grep -c '_bottom.ppm') bottom shots"
    grep -E "device:|Vulkan|pipeline check|the renderer|screens|shot" "$d/stderr.txt" "$d/stdout.txt" | head -20 | cut -c1-220 || true
    tail -3 "$d/stderr.txt" | cut -c1-220
}

# the PPM shots to PNG with the tree's own lodepng (no python or imagemagick in the image)
stage_png() {
    local d=$W/view/shots t=/s7/mh4n-src/native/third_party/png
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
    for f in "$W"/view/display/*.ppm; do
        [ -f "$f" ] || continue
        "$W/ppm2png" "$f" "/out/display/$(basename "$f" .ppm).png"
        n=$((n + 1))
    done
    cp "$W/view/stderr.txt" /out/stderr.txt 2>/dev/null || true
    cp "$W/view/stdout.txt" /out/stdout.txt 2>/dev/null || true
    (cd /out && sha256sum shots/*.png display/*.png > SHA256SUMS)
    echo "png: $n shots to /out/shots"
}

case "${1:-}" in
    probe) stage_probe ;;
    run) stage_run ;;
    png) stage_png ;;
esac
