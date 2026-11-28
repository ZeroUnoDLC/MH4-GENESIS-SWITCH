#!/usr/bin/env bash
# G06: Dekopon dfba28f5 with upstream's recompiled CPU backend for svc_test, as an NRO.
# Runs in the pinned devkitA64 image with: the mh4g-g03 volume at /work (dekopon-g06, a copy of
# the E11 control tree, and nxvk), mh4g-g04 at /g04 read-only (MH4UltimateDC 68251476 and the
# svc_test program and C that tests/test_port.py's builder wrote to /g04/svc in E10), the MH4
# Genesis tree at /mh4g read-only, and logs and artifacts at /out. See docs/EXPERIMENTOS.md (E13).
#
#   g06_hybrid.sh prepare       apply runtime/dekopon/patches (once), stage the inputs
#   g06_hybrid.sh zones         re-apply only patches/0006 and 0005 (ADR-002), 0007 (ADR-003) and
#                               0010 (Y2R with NEON, S3-10) to the Dekopon tree
#   g06_hybrid.sh port          re-stage only upstream's port/src with patches/0002
#   g06_hybrid.sh runtime       re-stage only upstream's recomp runtime with 0004's recomp.h (S2-14)
#                               and 0008 (ADR-003 M1)
#   g06_hybrid.sh diag-runtime  that runtime plus patches/0003 (S2-12)
#   g06_hybrid.sh probe-runtime that runtime plus patches/0009 (S3-02b experiment)
#   g06_hybrid.sh build         configure and build citra_switch_nro with MH4G_RUNTIME_DIR
#
# DIAG=1 builds the S2-12 diagnostic NRO (MH4G_RC_STATS, the runtime of diag-runtime) in its own
# build directory, so the normal build keeps its objects. It needs the inputs of prepare.
# PROF=1 builds the S2-15 NRO with Dekopon's zone profiler (ENABLE_ZONE_PROFILER, plus the zones
# and S2-17's wait report of patches/0005) in another directory; both go to stdout every 10 s.
# PROBE=N (1 or 2) builds the S3-02b experiment in the normal build directory: N extra page checks
# per guest memory access, with the runtime of probe-runtime. Its C has other flags, so the next
# normal build compiles the game's C again. Every stage that rewrites the runtime (runtime,
# prepare) also recompiles it, because the files get new times.
# The game's C for S2-14 and later comes from upstream's tools with patches/0004 applied
# (tools/emit_game.py); 0004's recomp.h also compiles C emitted without it.
#
# The guest program comes from GUEST_IN (its emitted C in src/ and GUEST_ELF), default svc_test
# from E10; the outputs are named after NAME (E13: g06, E14: g06b with tools/build_guest.py's
# page_test in /g04/page). For the game (S2-04), GUEST_IN=/g04/game/recomp (build_game.py, private)
# and GUEST_ELF= empty: the NRO then contains game code and stays on this machine.
set -euo pipefail

JOBS=${JOBS:-8}
GUEST_IN=${GUEST_IN:-/g04/svc}
# Without the colon: an explicitly empty GUEST_ELF (the game) must stay empty.
GUEST_ELF=${GUEST_ELF-svc_test.elf}
NAME=${NAME:-g06}
DIAG=${DIAG:-0}
PROF=${PROF:-0}
TREE=/work/dekopon-g06
PORT=/work/g06-port
GUEST=/work/g06-guest
UPSTREAM_RUNTIME=/g04/mh4u/tools/recomp/runtime
RUNTIME_ROOT=/work/g06-runtime
RUNTIME=$RUNTIME_ROOT/tools/recomp/runtime
DIAG_RUNTIME=/work/g06-runtime-diag
PROBE_RUNTIME=/work/g06-runtime-probe
PROBE=${PROBE:-0}
PATCHES=/mh4g/runtime/dekopon/patches
OUT=/out
mkdir -p "$OUT"

tree_patches() {
    # Patches over 0001 that touch none of its files, applied in order: their files go back to the
    # pinned commit and all of them are applied again whenever one changed. A stamp with their
    # hashes avoids rewriting (and recompiling) the files otherwise.
    local stamp="$TREE/$1" want patch
    shift
    want=$(sha256sum "$@" | cut -d' ' -f1 | tr '\n' ' ')
    if [ "$(cat "$stamp" 2>/dev/null)" = "$want" ]; then
        return
    fi
    # shellcheck disable=SC2046 # one path per line, no spaces
    git -C "$TREE" checkout -q -- $(sed -n 's|^+++ b/||p' "$@" | sort -u)
    for patch in "$@"; do
        git -C "$TREE" apply --check "$patch"
        git -C "$TREE" apply "$patch"
    done
    echo "$want" > "$stamp"
}

zones_patch() {
    # patches/0006, ADR-002's GPU synchronization for every build (tools/dekopon_gpu_sync.py), and
    # over it 0005, the profiler's zones, reports and experiments (tools/dekopon_zones.py), which
    # compile to nothing without ENABLE_ZONE_PROFILER. Apart, so that neither group rewrites the
    # other's files: 0007, ADR-003's map of the pages the fastmem arena mirrors
    # (tools/dekopon_fastmem.py), and 0010, the Y2R conversion with NEON (tools/dekopon_y2r.py).
    # On its own (stage `zones`) it leaves the guest's C alone.
    tree_patches .mh4g-gpu-patches "$PATCHES/0006-dekopon-gpu-sync.patch" \
        "$PATCHES/0005-dekopon-gpu-zones.patch"
    tree_patches .mh4g-fastmem-patches "$PATCHES/0007-dekopon-arena-pages.patch"
    tree_patches .mh4g-y2r-patches "$PATCHES/0010-dekopon-y2r-neon.patch"
}

port_sources() {
    # Upstream's backend and fibers, adapted to Horizon. On its own (stage `port`) it leaves the
    # guest's emitted C alone, so neither build directory recompiles the game for a 0002 change.
    test "$(git -C /g04/mh4u rev-parse HEAD)" = 68251476c441ef0c716967b8345f1b89988dc3c8
    rm -rf "$PORT" && mkdir -p "$PORT"
    cp /g04/mh4u/port/src/{arm_recomp.h,arm_recomp.cpp,fiber.h,fiber.cpp,fiber_arm64.S} "$PORT/"
    (cd "$PORT" && git apply --check "$PATCHES/0002-mh4u-port-switch.patch" &&
        git apply "$PATCHES/0002-mh4u-port-switch.patch")
}

runtime_sources() {
    # Upstream's recomp.h and rc_dll.c, with the runtime part of patches/0004 (S2-14: RC_TICKF,
    # the page table copy, cold slow paths), relative to upstream's root, and over it 0008
    # (ADR-003 M1: accesses through the fastmem arena, tools/recomp_arena.py), relative to the
    # runtime's folder. A change here recompiles all of the game's C.
    rm -rf "$RUNTIME_ROOT" && mkdir -p "$RUNTIME"
    cp "$UPSTREAM_RUNTIME"/{recomp.h,rc_dll.c} "$RUNTIME/"
    local only="--include=tools/recomp/runtime/recomp.h"
    (cd "$RUNTIME_ROOT" && git apply "$only" --check "$PATCHES/0004-recomp-nzcv-liveness.patch" &&
        git apply "$only" "$PATCHES/0004-recomp-nzcv-liveness.patch")
    (cd "$RUNTIME" && git apply --check "$PATCHES/0008-recomp-arena.patch" &&
        git apply "$PATCHES/0008-recomp-arena.patch")
    grep -q "RC_TICKF" "$RUNTIME/recomp.h"
    grep -q "RC_ARENA" "$RUNTIME/recomp.h"
}

prepare() {
    # Dekopon: the pinned commit with the G06 hooks. Re-applying them would touch core.h and
    # rebuild most of Dekopon, so a tree that already has exactly this patch is left alone.
    local hooks="$PATCHES/0001-dekopon-mh4g-hooks.patch"
    test "$(git -C "$TREE" rev-parse HEAD)" = dfba28f5e5342310c1ccff5963363be8512862f6
    if ! git -C "$TREE" apply --reverse --check "$hooks" 2>/dev/null; then
        git -C "$TREE" checkout -q -- .
        # The checkout also undid the patches tree_patches applies; without their stamps they are
        # applied again below (S3-05: a changed 0001 left 0007's ActiveArenaPages out).
        rm -f "$TREE"/.mh4g-*-patches
        git -C "$TREE" apply --check "$hooks"
        git -C "$TREE" apply "$hooks"
    fi
    zones_patch
    port_sources
    runtime_sources
    # The guest program and its emitted C.
    rm -rf "$GUEST" && mkdir -p "$GUEST"
    cp -r "$GUEST_IN/src" "$GUEST/"
    # The game has no ELF: Dekopon loads the director's dump from the SD (S2-04, GUEST_ELF=).
    if [ -n "$GUEST_ELF" ]; then
        cp "$GUEST_IN/$GUEST_ELF" "$OUT/$GUEST_ELF"
    fi
    {
        git -C "$TREE" diff --stat
        (cd "$PORT" && sha256sum ./*)
        echo "guest C: $(ls "$GUEST/src" | wc -l) files, $(du -sh "$GUEST/src" | cut -f1)"
        if [ -n "$GUEST_ELF" ]; then
            sha256sum "$OUT/$GUEST_ELF"
        fi
    } > "$OUT/$NAME-inputs.txt"
}

diag_runtime() {
    # The runtime of runtime_sources with the S2-12 event counters (all under RC_CALL_COUNTS).
    test -f "$RUNTIME/recomp.h"
    rm -rf "$DIAG_RUNTIME" && mkdir -p "$DIAG_RUNTIME"
    cp "$RUNTIME"/{recomp.h,rc_dll.c} "$DIAG_RUNTIME/"
    (cd "$DIAG_RUNTIME" && git apply --check "$PATCHES/0003-recomp-runtime-stats.patch" &&
        git apply "$PATCHES/0003-recomp-runtime-stats.patch")
    (cd "$DIAG_RUNTIME" && sha256sum ./*) > "$OUT/$NAME-diag-runtime.txt"
}

probe_runtime() {
    # The runtime of runtime_sources with S3-02b's extra page checks (all under RC_ACCESS_PROBE).
    test -f "$RUNTIME/recomp.h"
    rm -rf "$PROBE_RUNTIME" && mkdir -p "$PROBE_RUNTIME"
    cp "$RUNTIME"/{recomp.h,rc_dll.c} "$PROBE_RUNTIME/"
    (cd "$PROBE_RUNTIME" && git apply --check "$PATCHES/0009-recomp-access-probe.patch" &&
        git apply "$PATCHES/0009-recomp-access-probe.patch")
    (cd "$PROBE_RUNTIME" && sha256sum ./*) > "$OUT/$NAME-probe-runtime.txt"
}

build() {
    export SOURCE_DATE_EPOCH
    SOURCE_DATE_EPOCH=$(git -C "$TREE" log -1 --format=%ct)
    local dir="$TREE/build/switch" runtime="$RUNTIME" stats=OFF prof=OFF
    if [ "$DIAG" = 1 ] && [ "$PROF" = 1 ]; then
        echo "DIAG=1 and PROF=1 are separate builds" >&2
        exit 2
    fi
    if [ "$DIAG" = 1 ]; then
        dir="$TREE/build/switch-diag" runtime="$DIAG_RUNTIME" stats=ON
        test -f "$DIAG_RUNTIME/rc_dll.c"
    fi
    if [ "$PROF" = 1 ]; then
        dir="$TREE/build/switch-prof" prof=ON
    fi
    if [ "$PROBE" != 0 ]; then
        if [ "$DIAG" = 1 ] || [ "$PROF" = 1 ]; then
            echo "PROBE is a production build: not with DIAG=1 or PROF=1" >&2
            exit 2
        fi
        runtime="$PROBE_RUNTIME"
        grep -q "RC_ACCESS_PROBE" "$PROBE_RUNTIME/recomp.h"
    fi
    cmake -S "$TREE" -B "$dir" -G Ninja \
        -DCMAKE_TOOLCHAIN_FILE="$DEVKITPRO/cmake/Switch.cmake" -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DNXVK_ROOT=/work/nxvk -DENABLE_LSFG=OFF \
        -DCMAKE_EXE_LINKER_FLAGS_RELEASE="-Wl,-Map=$dir/citra_switch.map" \
        -DMH4G_RUNTIME_DIR=/mh4g/runtime/dekopon -DMH4G_PORT_SRC="$PORT" \
        -DMH4G_RECOMP_RUNTIME="$runtime" -DMH4G_RECOMP_SRC="$GUEST/src" -DMH4G_RC_STATS="$stats" \
        -DMH4G_RC_PROBE="$PROBE" -DENABLE_ZONE_PROFILER="$prof"
    cmake --build "$dir" --target citra_switch_nro --parallel "$JOBS"
    local nro elf
    nro=$(find "$dir" -name '*.nro' -print -quit)
    elf=$(find "$dir" -name citra_switch.elf -print -quit)
    cp "$nro" "$OUT/dekopon-$NAME.nro"
    cp "$elf" "$OUT/citra_switch-$NAME.elf"
    gzip -9c "$dir/citra_switch.map" > "$OUT/citra_switch-$NAME.map.gz"
    sha256sum "$OUT/dekopon-$NAME.nro" "$OUT/citra_switch-$NAME.elf" > "$OUT/dekopon-$NAME-sha256.txt"
}

case "${1:-}" in
    prepare) prepare ;;
    zones) zones_patch ;;
    port) port_sources ;;
    runtime) runtime_sources ;;
    diag-runtime) diag_runtime ;;
    probe-runtime) probe_runtime ;;
    build) build ;;
    *) echo "usage: $0 prepare|zones|port|runtime|diag-runtime|probe-runtime|build" >&2; exit 2 ;;
esac
