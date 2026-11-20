#!/usr/bin/env bash
# G03: builds the Dekopon control NRO (Vulkan/NXVK, LSFG off) at the pinned revision.
# Sources and builds live in /work (Docker volume mh4g-g03) and logs go to /out.
# See docs/EXPERIMENTOS.md (E11) for the host commands and the images each stage runs in.
#
#   g03_dekopon.sh fetch    Dekopon submodules (recursive) and the source manifest   [devkitA64 image]
#   g03_dekopon.sh nxvk     NXVK driver archives with `make driver CONTAINER=`        [NXVK toolchain image]
#   g03_dekopon.sh build    portlibs, then the citra_switch_nro target                [devkitA64 image]
set -euo pipefail

DEKOPON_SHA=dfba28f5e5342310c1ccff5963363be8512862f6
JOBS=${JOBS:-8}
WORK=/work
OUT=/out
mkdir -p "$OUT"

fetch() {
    test "$(git -C "$WORK/dekopon" rev-parse HEAD)" = "$DEKOPON_SHA"
    git -C "$WORK/dekopon" submodule update --init --recursive --depth 1 --jobs 8
    {
        echo "dekopon $(git -C "$WORK/dekopon" rev-parse HEAD)"
        echo "nxvk $(git -C "$WORK/nxvk" rev-parse HEAD) (branch switch; Dekopon has no gitlink for externals/nxvk)"
        git -C "$WORK/dekopon" submodule status --recursive
    } > "$OUT/sources.txt"
}

nxvk() {
    # NXVK's scripts hardcode /work as the repository root (RUST_TARGET_PATH=/work/switch/rust,
    # the sysroot, rustc-switch.sh). Run this stage with only the volume's nxvk folder mounted at
    # /work (--mount ...,volume-subpath=nxvk); with the whole volume there, Rust can't find the
    # aarch64-switch-horizon target (E11).
    cd /work
    test -f switch/rust/aarch64-switch-horizon.json
    make driver CONTAINER= DEVKITPRO=/opt/devkitpro
    {
        rustc --version
        cargo --version
        meson --version
        bindgen --version
        cbindgen --version
        dkp-pacman -Q devkitA64 libnx switch-tools 2>/dev/null || true
    } > "$OUT/nxvk-toolchain.txt"
    (cd switch/build/cross && sha256sum src/nouveau/vulkan/libnvk.a) > "$OUT/nxvk-sha256.txt"
}

build() {
    dkp-pacman -Sy --noconfirm --needed switch-freetype switch-bzip2 switch-libpng switch-zlib \
        switch-curl switch-libjpeg-turbo
    dkp-pacman -Q > "$OUT/dekopon-pacman-Q.txt"
    # GenerateBuildInfo.cmake embeds string(TIMESTAMP) in scm_rev; pin it to the commit date so the
    # NRO only changes when the sources do (E11).
    export SOURCE_DATE_EPOCH
    SOURCE_DATE_EPOCH=$(git -C "$WORK/dekopon" log -1 --format=%ct)
    cmake -S "$WORK/dekopon" -B "$WORK/dekopon/build/switch" -G Ninja \
        -DCMAKE_TOOLCHAIN_FILE="$DEVKITPRO/cmake/Switch.cmake" -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DNXVK_ROOT="$WORK/nxvk" -DENABLE_LSFG=OFF \
        -DCMAKE_EXE_LINKER_FLAGS_RELEASE="-Wl,-Map=$WORK/dekopon/build/switch/citra_switch.map"
    cmake --build "$WORK/dekopon/build/switch" --target citra_switch_nro --parallel "$JOBS"
    local nro elf
    nro=$(find "$WORK/dekopon/build/switch" -name '*.nro' -print -quit)
    elf=$(find "$WORK/dekopon/build/switch" -name citra_switch.elf -print -quit)
    sha256sum "$nro" "$elf" > "$OUT/dekopon-sha256.txt"
    cp "$nro" "$elf" "$OUT/"
    gzip -9c "$WORK/dekopon/build/switch/citra_switch.map" > "$OUT/citra_switch.map.gz"
}

case "${1:-}" in
    fetch) fetch ;;
    nxvk) nxvk ;;
    build) build ;;
    *) echo "usage: $0 fetch|nxvk|build" >&2; exit 2 ;;
esac
