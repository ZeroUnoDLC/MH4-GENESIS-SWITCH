#!/usr/bin/env bash
# S6-07: MH4UltimateDC's `native` runtime (4115c4e), its headless modules built for Horizon with
# devkitA64 (GCC 15.2, libnx 4.12) as static libraries. Cross-compilation on the PC: nothing here
# runs on the console. See docs/platform/native-switch-build.md and ADR-005.
#
# Runs in the pinned toolchain image (mh4g-nxvk:a5841f80, FROM devkitA64 r29.2) with:
#   /work    the Docker volume mh4g-s6 (the tree /work/native-src and the build /work/build-switch)
#   /tools   this repo's tools/ (read-only)
#   /runtime this repo's runtime/ (read-only; the patches are /runtime/switch_native/patches)
# The upstream clone (upstream/MH4UltimateDC-native) is a git worktree whose .git points to a
# Windows path, so the container cannot `git clone` it; the host exports the pinned commit as a
# tar and `prepare` reads it from stdin (LF line endings: the working tree has CRLF).
#
#   W=$(pwd -W); IMG=mh4g-nxvk:a5841f80; docker volume create mh4g-s6
#   git -C upstream/MH4UltimateDC-native -c core.autocrlf=false -c core.eol=lf archive --format=tar 4115c4e |
#     MSYS_NO_PATHCONV=1 docker run --rm -i -v mh4g-s6:/work -v "$W/tools:/tools:ro" \
#       -v "$W/runtime:/runtime:ro" $IMG bash /tools/s6_native.sh prepare
#   MSYS_NO_PATHCONV=1 docker run --rm -e JOBS=8 -v mh4g-s6:/work -v "$W/tools:/tools:ro" \
#     -v "$W/runtime:/runtime:ro" $IMG bash /tools/s6_native.sh switch-modules
#   MSYS_NO_PATHCONV=1 docker run --rm -v mh4g-s6:/work -v "$W/tools:/tools:ro" $IMG bash /tools/s6_native.sh link-check
#
# Stages:
#   prepare         the tree /work/native-src: the tar on stdin (first time, or FORCE=1) becomes a
#                   git repository with one baseline commit (checks the commit id of the tar), then
#                   runtime/switch_native/patches/*.patch are applied in order with `git apply`.
#                   Idempotent: a stamp with the hashes of the patches skips a second run; if a
#                   patch changed, the tree goes back to the baseline and all of them are applied.
#   switch-modules  configure with Switch.cmake (Release, MH4N_APP=OFF, tests and -Werror off) into
#                   /work/build-switch and build the headless modules (MODULES below).
#   link-check      links every built module whole into a throwaway ELF with the NRO's specs, to find
#                   what compiles but does not link (S6-07 found pread/pwrite this way). Needs no
#                   game code. Fails on any undefined reference.
#   vkprobe         S6-10: native's `mh4n_vkprobe` as an NRO that links NXVK statically (patches 0020-0023),
#                   to measure on the console what the driver gives plume. Own build directory
#                   /work/build-vkprobe (the same tree and patches as above; it needs prepare first).
#                   NXVK is only read: mount the `nxvk` folder of the volume mh4g-g03 at /nxvk (NXVK_ROOT),
#                   with libnvk.a and the 17 support archives built (docs/platform/dekopon-nxvk.md). The
#                   NRO goes to /out (the mounted artifacts folder) as mh4n_vkprobe.nro, as send/dekopon-game.nro
#                   (the one name every NRO sent to the console has) and with SHA256SUMS. Nothing runs here.
#                     A=artifacts/S6-10-20261128; mkdir -p "$A"
#                     MSYS_NO_PATHCONV=1 docker run --rm -e JOBS=8 -v mh4g-s6:/work -v "$W/tools:/tools:ro" \
#                       --mount type=volume,src=mh4g-g03,dst=/nxvk,volume-subpath=nxvk,readonly \
#                       -v "$W/$A:/out" $IMG bash /tools/s6_native.sh vkprobe
#   clean           removes /work/build-switch and /work/build-vkprobe.
set -euo pipefail

EXPECTED_COMMIT=4115c4ec4746ea5649bdff7ce0d68ec1a2ea933f
JOBS=${JOBS:-8}
TREE=/work/native-src
BUILD=/work/build-switch
PATCHES=${PATCHES:-/runtime/switch_native/patches}
# S6-07 owns 0001-0009, S6-08 0010-0019 and S6-10 0020-0029; S6-08's are rebased on S6-07's and S6-10's
# on both, so the whole series applies in order (checked on 2026-11-28: the 52 modules build and link
# with it, default options). PATCH_GLOB='000?-*.patch' applies only S6-07's range.
PATCH_GLOB=${PATCH_GLOB:-*.patch}
TOOLCHAIN=/opt/devkitpro/cmake/Switch.cmake
GIT_ID=(-c user.name=s6 -c user.email=none)

# Headless set: no renderer (gpu backends, fragment/shader/texture, present, swapchain, vkprobe,
# hdpack, native/app), no SDL3. gpu_gx and gpu_null are what the runtime's default `null` GPU needs.
CORE_MODULES="common memory cpu loader kernel ipc runtime platform perf layeredfs code_patch
 audio dsp_hle audio_out input_live input_script applets gpu_gx gpu_null ir_device
 services_ac services_act services_am services_apt services_boss services_cam services_cecd
 services_cfg services_dsp services_err services_frd services_fs services_gsp services_hid
 services_http services_ir services_ndm services_nim services_nwm services_ptm services_soc
 services_srv services_y2r"
# Not needed to boot, but headless and cheap: replay and capture tools' modules, the null display.
EXTRA_MODULES="cpu_interp dsp_replay ipc_replay shots screen_layout display_mem gpu_capture gpu_pica"
MODULES=${MODULES:-"$CORE_MODULES $EXTRA_MODULES"}

run() { echo "+ $*"; "$@"; }

targets() { # mh4n_fmt first, then the modules
    echo -n "mh4n_fmt"
    for m in $MODULES; do echo -n " mh4n_$m"; done
    echo
}

stage_prepare() {
    git config --global --add safe.directory '*'
    if [ "${FORCE:-0}" = 1 ] || [ ! -d "$TREE/.git" ]; then
        if [ -t 0 ]; then
            echo "prepare: first run needs the tar of $EXPECTED_COMMIT on stdin (see the usage at the top)" >&2
            exit 2
        fi
        run rm -rf "$TREE" "$TREE.stamp"
        run mkdir -p "$TREE"
        cat > /work/upstream.tar
        got=$(git get-tar-commit-id < /work/upstream.tar)
        if [ "$got" != "$EXPECTED_COMMIT" ]; then
            echo "prepare: the tar is $got, expected $EXPECTED_COMMIT" >&2
            exit 2
        fi
        run tar -xf /work/upstream.tar -C "$TREE"
        rm -f /work/upstream.tar
        (cd "$TREE" && git init -q && git add -A >/dev/null && git "${GIT_ID[@]}" commit -qm "upstream $EXPECTED_COMMIT" \
            && git tag -f s6-base >/dev/null)
    fi
    cd "$TREE"
    local want
    want=$(cat "$PATCHES"/$PATCH_GLOB | sha256sum | cut -d' ' -f1)
    if [ -f "$TREE.stamp" ] && [ "$(cat "$TREE.stamp")" = "$want" ]; then
        echo "prepare: the patches in $PATCHES are already applied (stamp $want); nothing to do"
        return
    fi
    run git reset -q --hard s6-base
    run git clean -fdq
    local p
    for p in "$PATCHES"/$PATCH_GLOB; do
        echo "+ git apply $(basename "$p")"
        git apply --check "$p"
        git apply "$p"
    done
    echo "$want" > "$TREE.stamp"
    git status --short
}

stage_modules() {
    [ -d "$TREE/native" ] || { echo "switch-modules: run prepare first" >&2; exit 2; }
    local t
    t=$(targets)
    local start=$SECONDS
    run cmake -S "$TREE/native" -B "$BUILD" -G Ninja -DCMAKE_TOOLCHAIN_FILE="$TOOLCHAIN" \
        -DCMAKE_BUILD_TYPE=Release -DMH4N_APP=OFF -DMH4N_TESTS=OFF -DMH4N_WERROR=OFF
    # shellcheck disable=SC2086
    run ninja -C "$BUILD" -j "$JOBS" $t 2>&1 | tee "$BUILD.log"
    echo "build time: $((SECONDS - start)) s"
    echo "--- static libraries (bytes, file) ---"
    local total=0 n=0 f size
    for f in $t; do
        f="$BUILD/lib/lib$f.a"
        [ -f "$f" ] || { echo "MISSING $f" >&2; exit 1; }
        size=$(stat -c %s "$f")
        printf '%10d  %s\n' "$size" "$(basename "$f")"
        total=$((total + size))
        n=$((n + 1))
    done
    echo "$n libraries, $total bytes"
    echo "compiler warnings: $(grep -c "warning:" "$BUILD.log" || true) (log: $BUILD.log)"
}

stage_link_check() {
    [ -d "$BUILD/lib" ] || { echo "link-check: run switch-modules first" >&2; exit 2; }
    local libs="" m dev=/opt/devkitpro
    for m in mh4n_fmt $(for x in $MODULES; do echo mh4n_$x; done); do libs="$libs $BUILD/lib/lib$m.a"; done
    printf 'int main() { return 0; }\n' > /tmp/s6_main.cpp
    echo "+ aarch64-none-elf-g++ -specs=switch.specs -fPIE ... (every module whole: $(echo $MODULES | wc -w) of them)"
    # -fPIE picks the `pic` multilib of libstdc++ and newlib; without it ld fails with "read-only segment has
    # dynamic relocations" (-z text in switch.specs). --start-group: the modules reference each other;
    # --whole-archive pulls in every static registration.
    # shellcheck disable=SC2086
    if $dev/devkitA64/bin/aarch64-none-elf-g++ -specs=$dev/libnx/switch.specs \
        -march=armv8-a+crc+crypto -mtune=cortex-a57 -mtp=soft -fPIE -O2 /tmp/s6_main.cpp \
        -Wl,--start-group -Wl,--whole-archive $libs -Wl,--no-whole-archive -Wl,--end-group \
        -L$dev/libnx/lib -lnx -o /tmp/s6_link.elf 2> /tmp/s6_link.log; then
        echo "link-check: OK ($(stat -c %s /tmp/s6_link.elf) bytes, every module whole)"
    else
        { grep -E "undefined reference" /tmp/s6_link.log | sed -E "s/.*undefined reference to //" | sort | uniq -c | sort -rn; } || true
        grep -vE "undefined reference|in function|^/opt/.*: in" /tmp/s6_link.log | head -5 || true
        exit 1
    fi
}

stage_vkprobe() {
    local nxvk=${NXVK_ROOT:-/nxvk} out=${OUT:-/out} vk=/work/build-vkprobe
    [ -d "$TREE/native" ] || { echo "vkprobe: run prepare first" >&2; exit 2; }
    [ -f "$nxvk/switch/build/cross/src/nouveau/vulkan/libnvk.a" ] || {
        echo "vkprobe: $nxvk/switch/build/cross/src/nouveau/vulkan/libnvk.a not found (mount the nxvk folder of mh4g-g03 at /nxvk)" >&2
        exit 2
    }
    [ -d "$out" ] || { echo "vkprobe: $out is not mounted (the artifacts folder)" >&2; exit 2; }
    local start=$SECONDS
    run cmake -S "$TREE/native" -B "$vk" -G Ninja -DCMAKE_TOOLCHAIN_FILE="$TOOLCHAIN" \
        -DCMAKE_BUILD_TYPE=Release -DMH4N_APP=OFF -DMH4N_TESTS=OFF -DMH4N_WERROR=OFF -DMH4N_NXVK_ROOT="$nxvk"
    run ninja -C "$vk" -j "$JOBS" mh4n_vkprobe_nx_nro 2>&1 | tee "$vk.log"
    echo "build time: $((SECONDS - start)) s"
    echo "compiler warnings: $(grep -c "warning:" "$vk.log" || true) (log: $vk.log)"
    # the driver is linked in: no dlopen in the final program
    if /opt/devkitpro/devkitA64/bin/aarch64-none-elf-nm "$vk/bin/mh4n_vkprobe_nx.elf" | grep -qE ' [TtWw] dlopen$'; then
        echo "vkprobe: the program defines dlopen" >&2
        exit 1
    fi
    mkdir -p "$out/send"
    cp "$vk/bin/mh4n_vkprobe.nro" "$out/mh4n_vkprobe.nro"
    cp "$vk/bin/mh4n_vkprobe.nro" "$out/send/dekopon-game.nro"
    cp "$vk.log" "$out/vkprobe-build.log"
    (cd "$out" && sha256sum mh4n_vkprobe.nro send/dekopon-game.nro | tee SHA256SUMS)
    echo "NRO: $(stat -c %s "$out/mh4n_vkprobe.nro") bytes; ELF: $(stat -c %s "$vk/bin/mh4n_vkprobe_nx.elf") bytes"
}

case "${1:-}" in
    prepare) stage_prepare ;;
    switch-modules) stage_modules ;;
    link-check) stage_link_check ;;
    vkprobe) stage_vkprobe ;;
    clean) run rm -rf "$BUILD" /work/build-vkprobe ;;
    *) sed -n '2,46p' "$0"; exit 2 ;;
esac
