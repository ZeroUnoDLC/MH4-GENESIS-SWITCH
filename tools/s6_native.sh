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
#
# S7-01: BASE=mh4n builds the same stages on 4u-native's mh4n/ folder (cd1b36ed, khorne-hub) with the series of
# runtime/switch_native/patches-mh4n, in the volume mh4g-s7 (tree /work/mh4n-src, builds /work/build-mh4n-*). BASE=native (the default) is
# stage 1, unchanged, in mh4g-s6. Every docker line below takes -e BASE=mh4n and the volume mh4g-s7 for the second; the tar of
# `prepare` is `git -C upstream/4u-native -c core.autocrlf=false -c core.eol=lf archive --format=tar cd1b36ed mh4n`. See
# docs/platform/native-switch-build-mh4n.md. Extra stage for mh4n:
#   renderer-try    S7-01: builds with `ninja -k 0` every library of the tree that is not in the headless set (the renderer: gpu backends,
#                   fragment, shader, texture, pipeline, native, present, swapchain, glslang, basisu...) and lists what compiled and the
#                   distinct errors. Run it after switch-modules (it reuses that build directory).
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
#   code-switch V   S6-09: the recompiled code of variant V as a static archive for Horizon (devkitA64 GCC 15.2,
#                   the G06 flags -O1 -ffp-contract=off -frounding-math -fno-strict-aliasing -fwrapv, no
#                   -fvisibility=hidden, rc_dll.c from the patched tree). Objects and libcode.a go to /code (the
#                   volume mh4g-s609a, created by the first run; the game's code is PRIVATE and stays in it).
#                     svc   svc_test (mh4g-s608:/svc/emit/src at /s608), RC_NATIVE RC_STATIC_CODE RC_PREEMPT_DIRECT
#                           (real-time mode, rc_build_mode 1)
#                     g1    the game (mh4g-g04:/s1/new/src at /g04), RC_NATIVE RC_NATIVE_DETERMINISTIC RC_STATIC_CODE
#                           (the deterministic mode, rc_build_mode 2, for the trace comparison; no PREEMPT_DIRECT: 0011)
#                     g1rt  the game, RC_NATIVE RC_STATIC_CODE RC_PREEMPT_DIRECT (real-time mode 1, for the CPU per frame)
#                   A stamp (the flags, the runtime header and the list of sources) skips a rebuild; FORCE=1 redoes it.
#                   The game takes ~7-10 minutes with JOBS=14 (about 1 GB of RAM per job).
#                     MSYS_NO_PATHCONV=1 docker run --rm -e JOBS=14 -v mh4g-s6:/work -v mh4g-s609a:/code -v "$W/tools:/tools:ro" \
#                       -v mh4g-s608:/s608:ro -v mh4g-g04:/g04:ro $IMG bash /tools/s6_native.sh code-switch g1
#                   S7-05: with PICA_ROMFS=/s609/game/romfs.bin (the volume mh4g-s609 mounted read-only at /s609) it also makes the game's
#                   geometry shaders as C (tools/pica_native.py of the patched tree) and adds them to libcode.a as pica_native.o: the
#                   PICA programs the renderer's CPU vertex path runs compiled. PRIVATE: the C stays in /code (pica-V/). The NRO
#                   (runner-nro) then links the table (-Wl,-u,pica_native_table). Without PICA_ROMFS the member is taken out.
#   runner-nro V    S6-09: native's runner as an NRO (patches 0030-0034) linking the archive of variant V
#                   (-DMH4N_STATIC_CODE_LIBRARY; -DMH4N_PREEMPT_DIRECT for svc and g1rt). Build directory
#                   /work/build-nro-V. To /out: mh4u_native_runner.nro, send/dekopon-game.nro (the one name every NRO
#                   sent to the console has), SHA256SUMS and the build log; for svc also the guest ELF the code was
#                   emitted from, as sd/switch/mh4g/native/svc_test.elf. Nothing runs here.
#                     A=artifacts/S6-09-20261128/g1; mkdir -p "$A"
#                     MSYS_NO_PATHCONV=1 docker run --rm -e JOBS=14 -v mh4g-s6:/work -v mh4g-s609a:/code:ro -v "$W/tools:/tools:ro" \
#                       -v mh4g-s608:/s608:ro -v "$W/$A:/out" $IMG bash /tools/s6_native.sh runner-nro g1
#   devices-test    S6-11: the unit test of native/tests/horizon_devices_test.cpp (the pure parts of the Horizon audio sink and
#                   input source: resampler, audio pump, pad/stick/touch mapping), compiled standalone with clang on the PC
#                   image (it needs only the module's two sources, audio_out's stream and drift controller and doctest) and run.
#                   The module's other files (libnx) build in switch-modules and in the NROs; the PC build of the whole tree
#                   (pc-check) compiles the pure ones too. Needs the prepared tree /work/native-src (mh4g-s6) and /work rw:
#                     MSYS_NO_PATHCONV=1 docker run --rm -v mh4g-s6:/work -v "$W/tools:/tools:ro" \
#                       opensauce04/azahar-build-environment@sha256:b62af13c7c6bf17bb530aa56ce67458f1cfba44379055865af0d12fbd060e2cd \
#                       bash /tools/s6_native.sh devices-test
#   runner-nro view S7-02 (BASE=mh4n): the runner of the real-time game (the code of g1rt, -DMH4N_PREEMPT_DIRECT) in the NRO that has the
#                   renderer of 4u-native, native's swapchain and present modules, the Horizon display module and the Vulkan driver
#                   NXVK linked in (patches 0050-0054; `--view`, or `--gpu native-display --display`, shows the game on the console's
#                   screen). Same mounts as `vkprobe` for the driver (the nxvk folder of mh4g-g03 at /nxvk) and as `runner-nro g1rt` for the
#                   code. Build directory /work/build-mh4n-nro-view. Prints the warnings and checks that the driver's entry point, the
#                   presenter and the renderer are in the program.
#                     A=artifacts/S7-02-20261129/view; mkdir -p "$A"
#                     MSYS_NO_PATHCONV=1 docker run --rm -e BASE=mh4n -e JOBS=14 -v mh4g-s7:/work -v mh4g-s609a:/code:ro -v "$W/tools:/tools:ro" \
#                       -v "$W/runtime:/runtime:ro" --mount type=volume,src=mh4g-g03,dst=/nxvk,volume-subpath=nxvk,readonly \
#                       -v "$W/$A:/out" $IMG bash /tools/s6_native.sh runner-nro view
#   clean           removes /work/build-switch, /work/build-vkprobe and /work/build-nro-*.
#
# S6-11 (patches 0040-0043): the NROs of the three variants carry `--audio horizon` (audout, 48 kHz, the stream of native with the
# drift controller and a cubic resampler) and `--input-source horizon` (pad, touch, quit combo); `--play` is both. They are off
# unless asked for, and make nothing with --deterministic, so the traces of g1 do not change.
set -euo pipefail

# BASE selects the tree. native (default): MH4UltimateDC `native` 4115c4e, the series of stage 1 (runtime/switch_native/patches),
# volume mh4g-s6. mh4n (S7-01): the mh4n/ folder of 4u-native cd1b36ed (khorne-hub), the rebased series in
# runtime/switch_native/patches-mh4n, volume mh4g-s7; the tree is its mh4n/ folder (tar --strip-components=1), so the
# paths inside it (native/, port/, tools/) are the same as native's. Build directories carry the base in their name.
BASE=${BASE:-native}
case "$BASE" in
    native)
        EXPECTED_COMMIT=4115c4ec4746ea5649bdff7ce0d68ec1a2ea933f
        TREE=/work/native-src; BP=/work/build; BASE_TAG=s6-base; STRIP=0
        DEFAULT_PATCHES=/runtime/switch_native/patches ;;
    mh4n)
        EXPECTED_COMMIT=cd1b36ed502c4a457497ee457ab64ebeae220bb4
        TREE=/work/mh4n-src; BP=/work/build-mh4n; BASE_TAG=s7-base; STRIP=1
        DEFAULT_PATCHES=/runtime/switch_native/patches-mh4n ;;
    *) echo "BASE: native or mh4n" >&2; exit 2 ;;
esac
JOBS=${JOBS:-8}
BUILD=$BP-switch
PATCHES=${PATCHES:-$DEFAULT_PATCHES}
# S6-07 owns 0001-0009, S6-08 0010-0019, S6-10 0020-0029, S6-09 0030-0039 and S6-11 0040-0049; S6-08's are
# rebased on S6-07's and S6-10's on both, so the whole series applies in order (checked on 2026-11-28: the 52 modules build and link
# with it, default options). PATCH_GLOB='000?-*.patch' applies only S6-07's range.
PATCH_GLOB=${PATCH_GLOB:-*.patch}
TOOLCHAIN=/opt/devkitpro/cmake/Switch.cmake
GIT_ID=(-c user.name=s6 -c user.email=none)

# Headless set: no renderer (gpu backends, fragment/shader/texture, present, swapchain, vkprobe,
# hdpack, native/app), no SDL3. gpu_gx and gpu_null are what the runtime's default `null` GPU needs.
CORE_MODULES="common memory cpu loader kernel ipc runtime platform perf layeredfs code_patch
 audio dsp_hle audio_out input_live input_script horizon_devices applets gpu_gx gpu_null ir_device
 services_ac services_act services_am services_apt services_boss services_cam services_cecd
 services_cfg services_dsp services_err services_frd services_fs services_gsp services_hid
 services_http services_ir services_ndm services_nim services_nwm services_ptm services_soc
 services_srv services_y2r"
# Not needed to boot, but headless and cheap: replay and capture tools' modules, the null display.
EXTRA_MODULES="cpu_interp dsp_replay ipc_replay shots screen_layout display_mem gpu_capture gpu_pica"
# mh4n (4u-native) adds modules the headless set needs at link time (found by link-check, S7-01): net (rooms, hubs; platform needs it)
# with its enet, mods (the fs service and the loader call it), cheats, the PNG/zlib of the HD packs (platform), and the renderer's
# queue with the backend core and plume that display_mem links (the renderer proper, S7-02, is built by the renderer-try stage).
if [ "$BASE" = mh4n ]; then
    EXTRA_MODULES="$EXTRA_MODULES net enet mods cheats hdpack_lodepng gpu_queue gpu_backend_core rhi_plume gpu_backend_plume"
fi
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
        run tar -xf /work/upstream.tar -C "$TREE" --strip-components="$STRIP"
        rm -f /work/upstream.tar
        (cd "$TREE" && git init -q && git add -A >/dev/null && git "${GIT_ID[@]}" commit -qm "upstream $EXPECTED_COMMIT" \
            && git tag -f "$BASE_TAG" >/dev/null)
    fi
    cd "$TREE"
    local want
    want=$(cat "$PATCHES"/$PATCH_GLOB | sha256sum | cut -d' ' -f1)
    if [ -f "$TREE.stamp" ] && [ "$(cat "$TREE.stamp")" = "$want" ]; then
        echo "prepare: the patches in $PATCHES are already applied (stamp $want); nothing to do"
        return
    fi
    run git reset -q --hard "$BASE_TAG"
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


# S7-01: what of the renderer (everything that is a static library of the tree and not in the headless set) compiles for Horizon
# as it is, before S7-02 fixes it. `ninja -k 0` keeps going after a failure; the summary lists every library built or failed and the
# distinct compiler errors with their file. Needs prepare and switch-modules (it reuses their build directory). BASE=mh4n only.
stage_renderer_try() {
    [ -d "$BUILD/lib" ] || { echo "renderer-try: run switch-modules first" >&2; exit 2; }
    local all headless r log=$BUILD-renderer.log
    all=$(cd "$BUILD" && ninja -t targets all | sed -n 's#^lib/lib\(mh4n_[A-Za-z0-9_]*\)\.a:.*#\1#p' | sort -u)
    headless=$(targets | tr ' ' '\n' | sort -u)
    r=$(comm -23 <(echo "$all") <(echo "$headless") | grep -v -x -E 'mh4n_(gpu_queue|gpu_backend_core|rhi_plume|gpu_backend_plume|hdpack_lodepng|net|enet|mods|cheats)' || true)
    echo "renderer-try: $(echo "$r" | wc -w) libraries not in the headless set:"; echo $r
    set +e
    # shellcheck disable=SC2086
    (cd "$BUILD" && ninja -k 0 -j "$JOBS" $r) > "$log" 2>&1
    set -e
    echo "--- libraries (OK / FAILED) ---"
    local t
    for t in $r; do
        if [ -f "$BUILD/lib/lib$t.a" ]; then echo "OK      $t"; else echo "FAILED  $t"; fi
    done
    echo "--- failed objects: $(grep -c '^FAILED:' "$log" || true); distinct errors (file:line: message) ---"
    grep -E ': (fatal )?error:' "$log" | sed -E 's#/work/mh4n-src/##' | sort | uniq -c | sort -rn | head -${ERRORS:-60} || true
    echo "log: $log"
}

stage_vkprobe() {
    local nxvk=${NXVK_ROOT:-/nxvk} out=${OUT:-/out} vk=$BP-vkprobe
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

# The variants of the code for the console (see the usage at the top). Sets V_SRC, V_DEFS, V_DIRECT, V_NAME, V_CODE (the folder of
# /code whose libcode.a it links) and V_RENDERER (ON: the NRO with the renderer and NXVK, S7-02).
variant_of() {
    V_RENDERER=OFF
    V_CODE=$1
    case "$1" in
        svc)  V_SRC=/s608/svc/emit/src; V_DEFS="-DRC_NATIVE -DRC_STATIC_CODE -DRC_PREEMPT_DIRECT"; V_DIRECT=ON ;;
        g1)   V_SRC=/g04/s1/new/src;    V_DEFS="-DRC_NATIVE -DRC_NATIVE_DETERMINISTIC -DRC_STATIC_CODE"; V_DIRECT=OFF ;;
        g1rt) V_SRC=/g04/s1/new/src;    V_DEFS="-DRC_NATIVE -DRC_STATIC_CODE -DRC_PREEMPT_DIRECT"; V_DIRECT=ON ;;
        # S7-02: the game in real-time mode (the code of g1rt) in the NRO that has the renderer and the Vulkan driver (needs BASE=mh4n and /nxvk)
        view) V_SRC=/g04/s1/new/src;    V_DEFS="-DRC_NATIVE -DRC_STATIC_CODE -DRC_PREEMPT_DIRECT"; V_DIRECT=ON; V_RENDERER=ON; V_CODE=g1rt ;;
        *) echo "variant: svc, g1, g1rt or view" >&2; exit 2 ;;
    esac
    V_NAME=$1
}

# S7-05: the game's geometry shaders as C (4u-native's tools/pica_native.py, from the RomFS named by PICA_ROMFS: a game folder's
# romfs.bin, mounted read-only) compiled with the flags of the code and added to libcode.a as its own member, pica_native.o. The
# table it defines (pica_native_table, tools/recomp/runtime/pica_native.h) is what the renderer's CPU vertex path runs instead of
# interpreting (CodeLibrary::Symbol, patch 0066). The C is made from the game's own code: it is written into the volume /code only
# (pica-V/), PRIVATE, never into the repository or the artifacts. Without PICA_ROMFS the member is taken out (the interpreter only).
# Called by stage_code_switch (it reads its locals: cc, ar, flags, od, lib, rt, code).
pica_member() {
    local pst=$code/$V_NAME/pica.stamp pdir=$code/pica-$V_NAME
    if [ -z "${PICA_ROMFS:-}" ]; then
        if [ -f "$pst" ]; then
            "$ar" d "$lib" pica_native.o; rm -f "$pst" "$od/pica_native.o"
            echo "code-switch $V_NAME: the PICA programs are out of $lib (no PICA_ROMFS)"
        fi
        return
    fi
    [ -f "$PICA_ROMFS" ] || { echo "code-switch: PICA_ROMFS $PICA_ROMFS is not a file (mount the volume mh4g-s609 at /s609)" >&2; exit 2; }
    mkdir -p "$pdir"
    python3 -B "$TREE/tools/pica_native.py" --romfs "$PICA_ROMFS" -o "$pdir/pica_native.c" | sed 's#^[^:]*pica_native.c:#pica_native.c:#' | tee "$code/pica-$V_NAME.log"
    local pstamp
    pstamp=$({ echo "${flags[*]}"; sha256sum "$pdir/pica_native.c" "$rt/pica_native.h"; } | sha256sum | cut -d' ' -f1)
    if [ -f "$pst" ] && [ "$(cat "$pst")" = "$pstamp" ] && "$ar" t "$lib" | grep -qx pica_native.o; then
        echo "code-switch $V_NAME: pica_native.o is up to date in $lib"
        return
    fi
    "$cc" "${flags[@]}" -c "$pdir/pica_native.c" -o "$od/pica_native.o" || { echo "code-switch: pica_native.c does not compile" >&2; exit 1; }
    "$ar" rcs "$lib" "$od/pica_native.o"
    echo "$pstamp" > "$pst"
    echo "code-switch $V_NAME: pica_native.o in $lib ($(stat -c %s "$od/pica_native.o") bytes)"
}

stage_code_switch() {
    variant_of "${1:-}"
    [ "$V_RENDERER" = OFF ] || { echo "code-switch: view has no code of its own: it links the one of g1rt" >&2; exit 2; }
    local code=${CODE:-/code} rt=$TREE/tools/recomp/runtime dk=/opt/devkitpro/devkitA64/bin
    local cc=$dk/aarch64-none-elf-gcc ar=$dk/aarch64-none-elf-ar size=$dk/aarch64-none-elf-size
    [ -d "$rt" ] || { echo "code-switch: run prepare first" >&2; exit 2; }
    [ -d "$V_SRC" ] || { echo "code-switch: $V_SRC is not mounted" >&2; exit 2; }
    [ -d "$code" ] || { echo "code-switch: $code is not mounted (the volume mh4g-s609a)" >&2; exit 2; }
    local od=$code/obj-$V_NAME lib=$code/$V_NAME/libcode.a
    mkdir -p "$od" "$code/$V_NAME"
    # the flags of the hybrid's build of the game (tools/s6_rc_native.sh game-size) and of G06
    local flags=(-march=armv8-a+crc+crypto -mtune=cortex-a57 -mtp=soft -fPIE -ffunction-sections -D__SWITCH__
                 -O1 -ffp-contract=off -frounding-math -fno-strict-aliasing -fwrapv -w -fno-lto -std=gnu11
                 $V_DEFS "-I$rt" "-I$V_SRC")
    local stamp
    stamp=$({ echo "${flags[*]}"; sha256sum "$rt/recomp.h" "$rt/rc_dll.c"; (cd "$V_SRC" && ls -l --time-style=+ *.c | awk '{print $5, $6}'); } | sha256sum | cut -d' ' -f1)
    if [ "${FORCE:-0}" != 1 ] && [ -f "$lib" ] && [ -f "$code/$V_NAME/stamp" ] && [ "$(cat "$code/$V_NAME/stamp")" = "$stamp" ]; then
        echo "code-switch $V_NAME: $lib is up to date (stamp $stamp)"
        pica_member
        return
    fi
    rm -f "$od"/*.o "$od"/*.err "$lib" "$code/$V_NAME/stamp" "$code/$V_NAME/pica.stamp"
    echo "code-switch $V_NAME: $($cc --version | head -n1); defs: $V_DEFS; JOBS=$JOBS"
    local t0=$SECONDS
    ls "$V_SRC"/*.c "$rt/rc_dll.c" | xargs -P "$JOBS" -I{} sh -c \
        "f={}; b=\$(basename \$f .c); $cc ${flags[*]} -c \$f -o $od/\$b.o 2> $od/\$b.err || echo FAILED \$b"  > "$code/code-$V_NAME.log" 2>&1
    local built failed
    built=$(ls "$od"/*.o 2>/dev/null | wc -l)
    failed=$(grep -c FAILED "$code/code-$V_NAME.log" || true)
    echo "code-switch $V_NAME: $built objects, $failed failed, $((SECONDS - t0)) s"
    [ "$failed" = 0 ] || { echo "code-switch: some units failed (the messages quote the code: see $od/*.err in the volume)" >&2; exit 1; }
    "$ar" rcs "$lib" "$od"/*.o
    echo "$stamp" > "$code/$V_NAME/stamp"
    echo "libcode.a: $(stat -c %s "$lib") bytes; .text of the objects (sum of .text*): $("$size" -A "$od"/*.o | awk '/^\.text/ {s += $2} END {print s}') bytes"
    pica_member
}

stage_runner_nro() {
    variant_of "${1:-}"
    local code=${CODE:-/code} out=${OUT:-/out} b=$BP-nro-$V_NAME lib
    lib=$code/$V_CODE/libcode.a
    [ -d "$TREE/native" ] || { echo "runner-nro: run prepare first" >&2; exit 2; }
    [ -f "$lib" ] || { echo "runner-nro: $lib not found (run code-switch $V_CODE first)" >&2; exit 2; }
    [ -d "$out" ] || { echo "runner-nro: $out is not mounted (the artifacts folder)" >&2; exit 2; }
    local start=$SECONDS direct=() nxvk=() pica=()
    # S7-05 (0066): the game's PICA programs in the archive (code-switch with PICA_ROMFS): CodeLibrary::Symbol refers to the table
    # weakly, and a weak reference does not take pica_native.o out of the archive, so the link names the symbol. The flag goes in the
    # RELEASE variable: CMAKE_EXE_LINKER_FLAGS holds the toolchain's (-specs, -L libnx) and a -D of it would replace them
    # (-UCMAKE_EXE_LINKER_FLAGS puts a build directory that had it set back to the toolchain's)
    if /opt/devkitpro/devkitA64/bin/aarch64-none-elf-nm "$lib" 2>/dev/null | grep -qE ' T pica_native_table$'; then
        pica=(-DCMAKE_EXE_LINKER_FLAGS_RELEASE=-Wl,-u,pica_native_table)
        echo "runner-nro: $lib has the PICA table: the link names pica_native_table"
    else
        echo "runner-nro: $lib has no PICA table: the CPU vertex path interprets every program"
    fi
    [ "$V_DIRECT" = ON ] && direct=(-DMH4N_PREEMPT_DIRECT=ON)
    if [ "$V_RENDERER" = ON ]; then
        # S7-02: the Vulkan driver (NXVK, mounted as for `vkprobe`) and the renderer are linked into this NRO
        [ "$BASE" = mh4n ] || { echo "runner-nro view: needs BASE=mh4n (the renderer of 4u-native)" >&2; exit 2; }
        local nxroot=${NXVK_ROOT:-/nxvk}
        [ -f "$nxroot/switch/build/cross/src/nouveau/vulkan/libnvk.a" ] || {
            echo "runner-nro view: $nxroot/switch/build/cross/src/nouveau/vulkan/libnvk.a not found (mount the nxvk folder of mh4g-g03 at /nxvk)" >&2; exit 2; }
        nxvk=(-DMH4N_NXVK_ROOT="$nxroot")
    fi
    run cmake -S "$TREE/native" -B "$b" -G Ninja -DCMAKE_TOOLCHAIN_FILE="$TOOLCHAIN" \
        -DCMAKE_BUILD_TYPE=Release -DMH4N_APP=OFF -DMH4N_TESTS=OFF -DMH4N_WERROR=OFF \
        -DMH4N_STATIC_CODE_LIBRARY="$lib" "${direct[@]}" "${nxvk[@]}" "${pica[@]}" -UCMAKE_EXE_LINKER_FLAGS
    # The ELF takes the modules whole through link flags (runner/CMakeLists.txt, 0030 and 0055), so ninja has no edge from a
    # module's library to it: a rebuilt library left the old ELF and NRO, with the old hash (S7-04). The link takes seconds: redo it.
    rm -f "$b/bin/mh4u_native_runner_nx.elf" "$b/bin/mh4u_native_runner.nro"
    run ninja -C "$b" -j "$JOBS" mh4u_native_runner_nx_nro 2>&1 | tee "$b.log"
    echo "build time: $((SECONDS - start)) s"
    local warnings
    warnings=$(grep -c "warning:" "$b.log" || true)
    echo "compiler warnings: $warnings (log: $b.log)"
    local elf=$b/bin/mh4u_native_runner_nx.elf
    # the code is linked in: no dlopen in the program, and the game's table is there
    if /opt/devkitpro/devkitA64/bin/aarch64-none-elf-nm "$elf" | grep -qE ' [TtWw] dlopen$'; then
        echo "runner-nro: the program defines dlopen" >&2; exit 1
    fi
    /opt/devkitpro/devkitA64/bin/aarch64-none-elf-nm "$elf" | grep -E ' [TtDdBb] (rc_code_init|rc_build_mode|rc_preempt_word)$' || true
    if [ ${#pica[@]} -gt 0 ]; then
        /opt/devkitpro/devkitA64/bin/aarch64-none-elf-nm "$elf" | grep -E ' T pica_native_table$' ||
            { echo "runner-nro: the archive has the PICA table and the program does not" >&2; exit 1; }
    fi
    if [ "$V_RENDERER" = ON ]; then
        # the driver and the renderer are in the program: the loader's entry point, the GPU's registration (a static initialiser, so
        # checked by what it needs: the presenter and the renderer's entry), no sysconf left undefined
        local nmout
        nmout=$(/opt/devkitpro/devkitA64/bin/aarch64-none-elf-nm -C "$elf")
        echo "$nmout" | grep -E ' [TtWw] vk_icdGetInstanceProcAddr$' || { echo "runner-nro view: vk_icdGetInstanceProcAddr is not defined" >&2; exit 1; }
        echo "$nmout" | grep -E ' [TtWw] mh4n::swapchain::Presenter::Create' | head -1 || { echo "runner-nro view: the presenter is not linked" >&2; exit 1; }
        echo "$nmout" | grep -E ' [TtWw] mh4n::gpu::native::MakeNativeGpu' | head -1 || { echo "runner-nro view: the renderer is not linked" >&2; exit 1; }
    fi
    mkdir -p "$out/send"
    cp "$b/bin/mh4u_native_runner.nro" "$out/mh4u_native_runner.nro"
    cp "$b/bin/mh4u_native_runner.nro" "$out/send/dekopon-game.nro"
    cp "$b.log" "$out/runner-nro-build.log"
    if [ "$V_NAME" = svc ] && [ -f /s608/svc/emit/svc_test.elf ]; then
        mkdir -p "$out/sd/switch/mh4g/native"
        cp /s608/svc/emit/svc_test.elf "$out/sd/switch/mh4g/native/svc_test.elf"
    fi
    (cd "$out" && sha256sum mh4u_native_runner.nro send/dekopon-game.nro $(ls sd/switch/mh4g/native/svc_test.elf 2>/dev/null) | tee SHA256SUMS)
    echo "variant $V_NAME ($V_DEFS)"
    echo "NRO: $(stat -c %s "$out/mh4u_native_runner.nro") bytes; ELF: $(stat -c %s "$elf") bytes"
    /opt/devkitpro/devkitA64/bin/aarch64-none-elf-size -A "$elf" | awk '/^\.(text|rodata|data|bss) / {print "  ELF section " $1 ": " $2 " bytes"}'
}

# S6-09: the same runner and the same series of patches built for the PC (clang, the PC image of S6-08), with the same
# static svc_test code in both modes, to see that nothing of 0030-0034 broke the PC and that the deterministic static
# build (which S6-08 never ran) works. Needs: /work (mh4g-s6, prepared), /s608 (mh4g-s608, read-only: the emitted
# svc_test), /mh4g (this repository, read-only: the expected output) and /code (mh4g-s609a: the build directories).
#   MSYS_NO_PATHCONV=1 docker run --rm -e JOBS=14 -v mh4g-s6:/work -v mh4g-s609a:/code -v mh4g-s608:/s608:ro -v "$PWD":/mh4g:ro \
#     opensauce04/azahar-build-environment@sha256:b62af13c7c6bf17bb530aa56ce67458f1cfba44379055865af0d12fbd060e2cd \
#     bash /mh4g/tools/s6_native.sh pc-check
stage_pc_check() {
    local code=${CODE:-/code} rt=$TREE/tools/recomp/runtime emit=/s608/svc/emit
    local expected=/mh4g/upstream/MH4UltimateDC-native/port/tests/expected/svc_test.txt
    [ -f "$emit/svc_test.elf" ] && [ -f "$expected" ] && [ -d "$TREE/native" ] || { echo "pc-check: mounts missing" >&2; exit 2; }
    export PATH=/usr/lib/llvm-19/bin:$PATH
    local d=$code/pc; rm -rf "$d"; mkdir -p "$d"
    tr -d '\r' < "$expected" > "$d/expected.lf"
    local ok=1 v
    for v in rt det; do
        local defs="-DRC_NATIVE -DRC_STATIC_CODE" direct=()
        if [ $v = rt ]; then defs="$defs -DRC_PREEMPT_DIRECT"; direct=(-DMH4N_PREEMPT_DIRECT=ON); else defs="$defs -DRC_NATIVE_DETERMINISTIC"; fi
        mkdir -p "$d/obj-$v"
        for f in "$emit"/src/*.c "$rt/rc_dll.c"; do
            clang -O1 -fPIC -ffp-contract=off -frounding-math -fno-strict-aliasing -fwrapv -w $defs "-I$rt" "-I$emit/src" \
                -c "$f" -o "$d/obj-$v/$(basename "$f" .c).o"
        done
        ar rcs "$d/libcode-$v.a" "$d"/obj-$v/*.o
        cmake -S "$TREE/native" -B "$d/build-$v" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang \
            -DCMAKE_CXX_COMPILER=clang++ -DMH4N_TESTS=OFF -DMH4N_APP=OFF -DMH4N_STATIC_CODE_LIBRARY="$d/libcode-$v.a" "${direct[@]}" > "$d/cmake-$v.log" 2>&1
        cmake --build "$d/build-$v" --target mh4u_native_runner --parallel "$JOBS" > "$d/build-$v.log" 2>&1
        echo "pc-check $v: built, $(grep -c 'warning:' "$d/build-$v.log" || true) warnings"
        local n
        for n in 1 2; do
            local extra=(); [ $v = det ] && extra=(--deterministic)
            rm -rf "$d/user-$v-$n"
            set +e
            "$d/build-$v/bin/mh4u_native_runner" "$emit/svc_test.elf" --code static --ms 5000 --user "$d/user-$v-$n" \
                "${extra[@]}" --trace-svc "$d/$v-$n.trace" > "$d/$v-$n.raw" 2> "$d/$v-$n.err"
            echo "$v-$n exit=$?"
            set -e
            grep -o 'OutputDebugString:[0-9]*: .*' "$d/$v-$n.raw" | cut -d' ' -f2- > "$d/$v-$n.out" || true
            if cmp -s "$d/$v-$n.out" "$d/expected.lf"; then echo "$v-$n: output == expected ($(wc -l < "$d/$v-$n.out") lines)"
            else echo "$v-$n: output DIFFERS from expected"; ok=0; fi
            echo "$v-$n: $(grep -vc '^#' "$d/$v-$n.trace") SVC lines, sha256 after the first line $(tail -n +2 "$d/$v-$n.trace" | sha256sum | cut -c1-16)"
        done
        if [ $v = det ]; then
            if cmp -s <(tail -n +2 "$d/det-1.trace") <(tail -n +2 "$d/det-2.trace"); then echo "det: the two SVC traces are identical after the header"
            else echo "det: the two SVC traces DIFFER"; ok=0; fi
        fi
    done
    echo "pc-check: $([ $ok = 1 ] && echo PASS || echo FAIL)"
    [ $ok = 1 ]
}

# S6-11: the pure parts of the Horizon devices, tested on the PC (no console, no libnx). See the usage at the top.
stage_devices_test() {
    local t=$TREE/native o=/work/pc-test-s611
    [ -f "$t/src/horizon_devices/audio_pump.cpp" ] || { echo "devices-test: the tree has no horizon_devices (run prepare)" >&2; exit 2; }
    export PATH=/usr/lib/llvm-19/bin:$PATH
    mkdir -p "$o"
    clang++ -std=c++20 -O1 -g -Wall -Wextra -Werror -DMH4N_DEBUG_GUARD=0 -I"$t/include" -I"$t/src" -I"$t/third_party/doctest" \
        -I"$t/third_party/fmt/include" "$t/tests/horizon_devices_test.cpp" "$t/src/horizon_devices/audio_pump.cpp" \
        "$t/src/horizon_devices/input_map.cpp" "$t/src/audio_out/stream_sink.cpp" "$t/src/audio_out/drift_controller.cpp" \
        "$t/tests/support/test_main.cpp" "$t/tests/support/doctest_impl.cpp" -o "$o/horizon_devices_test"
    echo "devices-test: built with clang -Wall -Wextra -Werror, 0 warnings"
    "$o/horizon_devices_test"
}

case "${1:-}" in
    devices-test) stage_devices_test ;;
    pc-check) stage_pc_check ;;
    prepare) stage_prepare ;;
    switch-modules) stage_modules ;;
    link-check) stage_link_check ;;
    renderer-try) stage_renderer_try ;;
    vkprobe) stage_vkprobe ;;
    code-switch) stage_code_switch "${2:-}" ;;
    runner-nro) stage_runner_nro "${2:-}" ;;
    clean) run rm -rf "$BUILD" "$BP-vkprobe" "$BP-nro-svc" "$BP-nro-g1" "$BP-nro-g1rt" "$BP-nro-view" ;;
    *) sed -n '2,/^set -euo/p' "$0"; exit 2 ;;
esac
