#!/usr/bin/env bash
# S7-10: mh4n_hdpack.exe for Windows x64, built (cross-compiled) from the SAME pinned 4u-native tree and patch series the Docker tool
# uses (volume mh4g-build-work, folder mh4n-src, patches applied by `s6_native.sh prepare`), with llvm-mingw as upstream does
# (tools/build_game.py). The toolchain image is pinned by digest. The program is linked statically (-static: libc++, libunwind,
# winpthreads and the mingw-w64 CRT are inside), so it imports only Windows system DLLs.
# Run (from a shell where `docker` works):
#   tools/mh4g-build/exe/make_hdpack_exe.sh <out dir>
# which runs, in the pinned image:
#   docker run --rm -v mh4g-build-work:/work:ro -v <repo>/tools:/tools:ro -v <out>:/out <image> bash /tools/mh4g-build/exe/make_hdpack_exe.sh --inside
# Output /out/hdpack/mh4n_hdpack.exe and /out/hdpack/MANIFEST.txt (SHA-256, toolchain, tree commit, patch-series stamp, DLL imports).
# Nothing of the game is read or written: the tool's sources are the runtime tree's, and the .exe takes a texture pack as input.
set -euo pipefail
IMAGE=mstorsjo/llvm-mingw@sha256:069f854f06ad67c965ae0760a3f183787572bf8c4e177d33ca413bbf36779475
U4N_SHA=cd1b36ed502c4a457497ee457ab64ebeae220bb4

if [ "${1:-}" != "--inside" ]; then
    out=${1:?usage: make_hdpack_exe.sh <out dir>}
    mkdir -p "$out"
    winpath() { (cd "$1" && { pwd -W 2>/dev/null || pwd; }); }   # Git Bash needs the Windows form for docker -v
    here=$(winpath "$(dirname "$0")/../..")
    out_abs=$(winpath "$out")
    MSYS_NO_PATHCONV=1 docker run --rm -v mh4g-build-work:/work:ro -v "$here:/tools:ro" -v "$out_abs:/out" "$IMAGE" \
        bash /tools/mh4g-build/exe/make_hdpack_exe.sh --inside
    exit 0
fi

SRC=/work/mh4n-src/native
B=/tmp/build-hdpack-win
O=/out/hdpack
rm -rf "$B" "$O"; mkdir -p "$O"
CC=x86_64-w64-mingw32-clang
CXX=x86_64-w64-mingw32-clang++
# hdpack_win_compat.h (-include): the C library names the tree uses and this toolchain spells another way; a compiler flag, so
# the tree stays byte-for-byte the pinned one. hdpack_win.manifest: paths in UTF-8 (a folder called "Descargas de José" or a
# pack with Japanese names), Windows 10 1903 or later; older ones use their own code page.
COMPAT=/tools/mh4g-build/exe/hdpack_win_compat.h
echo '1 24 "/tools/mh4g-build/exe/hdpack_win.manifest"' > /tmp/hdpack.rc
x86_64-w64-mingw32-windres /tmp/hdpack.rc /tmp/hdpack-manifest.o
# Reproducibility: no timestamp and no build id in the PE (lld), sources seen under one fixed prefix, no debug info.
LINK="/tmp/hdpack-manifest.o -static -Wl,--no-insert-timestamp -Wl,--build-id=none -s"
export GIT_DIR=/nonexistent SOURCE_DATE_EPOCH=0
cmake -S "$SRC" -B "$B" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_SYSTEM_NAME=Windows \
    -DCMAKE_C_COMPILER=$CC -DCMAKE_CXX_COMPILER=$CXX -DCMAKE_RC_COMPILER=x86_64-w64-mingw32-windres \
    -DCMAKE_EXE_LINKER_FLAGS="$LINK" -DCMAKE_C_FLAGS="-ffile-prefix-map=$SRC=src" -DCMAKE_CXX_FLAGS="-ffile-prefix-map=$SRC=src -include $COMPAT" \
    -DMH4N_APP=OFF -DMH4N_TESTS=OFF -DMH4N_WERROR=OFF > /tmp/hdpack-win-cmake.log 2>&1 || { tail -30 /tmp/hdpack-win-cmake.log; exit 1; }
ninja -C "$B" -j "$(nproc)" mh4n_hdpack_tool > /tmp/hdpack-win-build.log 2>&1 || { grep -m6 -A8 "error:\|FAILED" /tmp/hdpack-win-build.log; exit 1; }
cp "$B/bin/mh4n_hdpack.exe" "$O/mh4n_hdpack.exe"
{
    echo "mh4n_hdpack.exe (Windows x64, static, no game content)"
    echo "sha256: $(sha256sum "$O/mh4n_hdpack.exe" | cut -d' ' -f1)"
    echo "size: $(stat -c %s "$O/mh4n_hdpack.exe")"
    echo "toolchain image: $IMAGE"
    echo "compiler: $($CXX --version | head -1)"
    echo "linker: $(x86_64-w64-mingw32-ld.lld --version 2>/dev/null | head -1 || true)"
    echo "tree: khorne-hub/4u-native $U4N_SHA folder mh4n/ + runtime/switch_native/patches-mh4n (series 0001-0176 without 0111)"
    echo "patch-series stamp (mh4n-src.stamp): $(cat /work/mh4n-src.stamp)"
    echo "cmake flags: Release, -static, MH4N_APP=OFF MH4N_TESTS=OFF"
    echo "DLL imports:"
    x86_64-w64-mingw32-objdump -p "$O/mh4n_hdpack.exe" | sed -n 's/^\s*DLL Name: /  /p' | sort -u
} > "$O/MANIFEST.txt"
cat "$O/MANIFEST.txt"
