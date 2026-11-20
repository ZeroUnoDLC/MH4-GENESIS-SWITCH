#!/usr/bin/env bash
# G04: builds MH4UltimateDC's headless mh4u_runner on Azahar (pinned commit + port patch) and runs
# tests/test_port.py, which compares svc_test under Azahar's JIT and under the recompiled backend.
# Runs inside upstream's pinned build image; sources and build live in /work (a Docker volume,
# fast and with LF checkouts) and logs go to /out. See docs/EXPERIMENTOS.md (E10) for the command.
#
#   g04_runner.sh fetch   clone both projects at the pinned revisions and apply the patch
#   g04_runner.sh build   configure and build mh4u_runner
#   g04_runner.sh test    run tests/test_port.py against the runner
set -euo pipefail

MH4U_TAG=v0.1.7
MH4U_SHA=68251476c441ef0c716967b8345f1b89988dc3c8
JOBS=${JOBS:-8}
WORK=/work
OUT=/out
mkdir -p "$OUT"

fetch() {
    if [ ! -d "$WORK/mh4u/.git" ]; then
        git clone --branch "$MH4U_TAG" --depth 1 https://github.com/CompaLarios18/MH4UltimateDC.git "$WORK/mh4u"
    fi
    test "$(git -C "$WORK/mh4u" rev-parse HEAD)" = "$MH4U_SHA"
    local azahar_sha
    azahar_sha=$(tr -d '\r\n' < "$WORK/mh4u/port/azahar/COMMIT")
    if [ ! -d "$WORK/azahar/.git" ]; then
        git clone https://github.com/azahar-emu/azahar.git "$WORK/azahar"
        git -C "$WORK/azahar" checkout --detach "$azahar_sha"
        git -C "$WORK/azahar" submodule update --init --recursive --depth 1
        git -C "$WORK/azahar" apply --check "$WORK/mh4u/port/azahar/azahar.patch"
        git -C "$WORK/azahar" apply "$WORK/mh4u/port/azahar/azahar.patch"
    fi
    test "$(git -C "$WORK/azahar" rev-parse HEAD)" = "$azahar_sha"
    {
        echo "mh4u $(git -C "$WORK/mh4u" rev-parse HEAD)"
        echo "azahar $(git -C "$WORK/azahar" rev-parse HEAD) + port/azahar/azahar.patch"
        git -C "$WORK/azahar" submodule status --recursive
    } > "$OUT/sources.txt"
}

build() {
    cmake -S "$WORK/azahar" -B "$WORK/build" -G Ninja \
        -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ \
        -DENABLE_QT=OFF -DENABLE_TESTS=OFF -DENABLE_ROOM=OFF -DENABLE_WEB_SERVICE=OFF \
        -DENABLE_SCRIPTING=OFF -DENABLE_CUBEB=OFF -DENABLE_OPENAL=OFF -DENABLE_LIBUSB=OFF \
        -DENABLE_VULKAN=OFF -DENABLE_OPENGL=OFF -DENABLE_SDL2=OFF -DCITRA_WARNINGS_AS_ERRORS=OFF \
        -DMH4U_PORT_DIR="$WORK/mh4u/port"
    cmake --build "$WORK/build" --target mh4u_runner --parallel "$JOBS"
    find "$WORK/build" -type f -name mh4u_runner -perm -u+x -print > "$OUT/runner-path.txt"
    sha256sum "$(head -n1 "$OUT/runner-path.txt")" > "$OUT/runner-sha256.txt"
}

test_port() {
    local runner
    runner=$(head -n1 "$OUT/runner-path.txt")
    # The image ships llvm-objcopy/llvm-readelf/llvm-nm 19 off PATH; without them every test skips.
    export PATH="/usr/lib/llvm-19/bin:$PATH"
    if ! python3 -c "import ensurepip" 2>/dev/null; then
        apt-get update -qq && apt-get install -y -qq python3-venv >/dev/null
    fi
    if [ ! -x "$WORK/venv/bin/python" ]; then
        python3 -m venv "$WORK/venv"
        "$WORK/venv/bin/python" -m pip install -q pyelftools==0.32 pytest==8.4.2 unicorn==2.1.4 capstone==5.0.6
    fi
    {
        clang --version | head -n1
        for tool in ld.lld llvm-objcopy llvm-readelf llvm-nm; do echo "$tool: $(command -v "$tool" || echo missing)"; done
        dpkg-query -W python3-venv llvm-19 clang-19 lld-19
        "$WORK/venv/bin/python" --version
        "$WORK/venv/bin/python" -m pip freeze
    } > "$OUT/test-env.txt"
    cd "$WORK/mh4u"
    MH4U_RUNNER="$runner" "$WORK/venv/bin/python" -m pytest -v -rs -p no:cacheprovider tests/test_port.py
}

case "${1:-}" in
    fetch) fetch ;;
    build) build ;;
    test) test_port ;;
    *) echo "usage: $0 fetch|build|test" >&2; exit 2 ;;
esac
