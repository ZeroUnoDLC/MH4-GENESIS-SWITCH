#!/usr/bin/env bash
# G06: Dekopon dfba28f5 with upstream's recompiled CPU backend for svc_test, as an NRO.
# Runs in the pinned devkitA64 image with: the mh4g-g03 volume at /work (dekopon-g06, a copy of
# the E11 control tree, and nxvk), mh4g-g04 at /g04 read-only (MH4UltimateDC 68251476 and the
# svc_test program and C that tests/test_port.py's builder wrote to /g04/svc in E10), the MH4
# Genesis tree at /mh4g read-only, and logs and artifacts at /out. See docs/EXPERIMENTOS.md (E13).
#
#   g06_hybrid.sh prepare   reset dekopon-g06, apply runtime/dekopon/patches, stage the inputs
#   g06_hybrid.sh build     configure and build citra_switch_nro with MH4G_RUNTIME_DIR
set -euo pipefail

JOBS=${JOBS:-8}
TREE=/work/dekopon-g06
PORT=/work/g06-port
GUEST=/work/g06-guest
PATCHES=/mh4g/runtime/dekopon/patches
OUT=/out
mkdir -p "$OUT"

prepare() {
    # Dekopon: back to the pinned commit, then the G06 hooks.
    test "$(git -C "$TREE" rev-parse HEAD)" = dfba28f5e5342310c1ccff5963363be8512862f6
    git -C "$TREE" checkout -q -- .
    git -C "$TREE" apply --check "$PATCHES/0001-dekopon-mh4g-hooks.patch"
    git -C "$TREE" apply "$PATCHES/0001-dekopon-mh4g-hooks.patch"
    # Upstream's backend and fibers, adapted to Horizon.
    test "$(git -C /g04/mh4u rev-parse HEAD)" = 68251476c441ef0c716967b8345f1b89988dc3c8
    rm -rf "$PORT" && mkdir -p "$PORT"
    cp /g04/mh4u/port/src/{arm_recomp.h,arm_recomp.cpp,fiber.h,fiber.cpp,fiber_arm64.S} "$PORT/"
    (cd "$PORT" && git apply --check "$PATCHES/0002-mh4u-port-switch.patch" &&
        git apply "$PATCHES/0002-mh4u-port-switch.patch")
    # The guest program and its emitted C.
    rm -rf "$GUEST" && mkdir -p "$GUEST"
    cp -r /g04/svc/src "$GUEST/"
    cp /g04/svc/svc_test.elf "$OUT/svc_test.elf"
    {
        git -C "$TREE" diff --stat
        (cd "$PORT" && sha256sum ./*)
        (cd "$GUEST/src" && sha256sum ./*)
        sha256sum "$OUT/svc_test.elf"
    } > "$OUT/g06-inputs.txt"
}

build() {
    export SOURCE_DATE_EPOCH
    SOURCE_DATE_EPOCH=$(git -C "$TREE" log -1 --format=%ct)
    cmake -S "$TREE" -B "$TREE/build/switch" -G Ninja \
        -DCMAKE_TOOLCHAIN_FILE="$DEVKITPRO/cmake/Switch.cmake" -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DNXVK_ROOT=/work/nxvk -DENABLE_LSFG=OFF \
        -DCMAKE_EXE_LINKER_FLAGS_RELEASE="-Wl,-Map=$TREE/build/switch/citra_switch.map" \
        -DMH4G_RUNTIME_DIR=/mh4g/runtime/dekopon -DMH4G_PORT_SRC="$PORT" \
        -DMH4G_RECOMP_RUNTIME=/g04/mh4u/tools/recomp/runtime -DMH4G_RECOMP_SRC="$GUEST/src"
    cmake --build "$TREE/build/switch" --target citra_switch_nro --parallel "$JOBS"
    local nro elf
    nro=$(find "$TREE/build/switch" -name '*.nro' -print -quit)
    elf=$(find "$TREE/build/switch" -name citra_switch.elf -print -quit)
    cp "$nro" "$OUT/dekopon-g06.nro"
    cp "$elf" "$OUT/citra_switch-g06.elf"
    gzip -9c "$TREE/build/switch/citra_switch.map" > "$OUT/citra_switch-g06.map.gz"
    sha256sum "$OUT/dekopon-g06.nro" "$OUT/citra_switch-g06.elf" > "$OUT/dekopon-g06-sha256.txt"
}

case "${1:-}" in
    prepare) prepare ;;
    build) build ;;
    *) echo "usage: $0 prepare|build" >&2; exit 2 ;;
esac
