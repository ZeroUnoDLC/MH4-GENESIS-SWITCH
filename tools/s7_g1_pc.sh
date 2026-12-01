#!/usr/bin/env bash
# S7-01: G1 deterministic on the PC with the mh4n base (4u-native cd1b36ed + runtime/switch_native/patches-mh4n), to compare
# with the reference of S6-09b (E92: svc 083bb72d, ipc 221f8e01, state 3263684a). Nothing runs on hardware.
# Everything is in Docker, in the PC image of S6-08/S6-09b. Needs:
#   mh4g-s7     the tree /s7/mh4n-src prepared by `BASE=mh4n tools/s6_native.sh prepare` (read-only here)
#   mh4g-s609   S6-09b's game folder /s609/game, G1's inputs /s609/g1-inputs, the user folder /s609/userbase,
#               and its traces /s609/g1/<variant>-<n>/{svc,ipc,state}.txt (read-only; the reference to compare with)
#   mh4g-g04    the game's generated C, PRIVATE (read-only at /g04)
#   mh4g-s7pc   new, this script's own work volume (/w): the runner build, the code library, the runs
# The runner is built from the patched tree with clang (the whole `mh4u_native_runner`, renderer modules included, as upstream's
# PC build) and the code library as S6-09b did: tools/recomp.build of the patched tree, --code-library --native --deterministic
# (rc_build_mode 2), --opt O1.
#
#   JOBS=14 tools/s7_g1_pc.sh build      # the runner (clang, Release)
#   JOBS=14 tools/s7_g1_pc.sh lib        # the game's C as a deterministic code library (~5 minutes); S7-05: with the game's geometry
#                                        # shaders compiled in (pica_native.c, made here from the RomFS; PICA=0 leaves it out)
#   tools/s7_g1_pc.sh run                # G1, 2 runs from a fresh copy of the user folder
#   tools/s7_g1_pc.sh compare            # hashes against E92 and the traces of S6-09b; the first difference if any
#   tools/s7_g1_pc.sh all
# The summary holds counts and SHA-256 only, no title data. Logs: /w/logs/<stage>.log.
set -euo pipefail

IMG_PC='opensauce04/azahar-build-environment@sha256:b62af13c7c6bf17bb530aa56ce67458f1cfba44379055865af0d12fbd060e2cd'
JOBS=${JOBS:-14}

if [ -z "${INSIDE:-}" ]; then
    stage=${1:-}
    case "$stage" in
        build|lib|run|compare) ;;
        all) for s in build lib run compare; do "$0" "$s"; done; exit 0 ;;
        *) sed -n '2,22p' "$0"; exit 2 ;;
    esac
    docker volume create mh4g-s7pc > /dev/null
    MSYS_NO_PATHCONV=1 docker run --rm -e INSIDE=1 -e JOBS="$JOBS" -e PC_STDLIB="${PC_STDLIB:-}" -v mh4g-s7pc:/w -v mh4g-s7:/s7:ro -v mh4g-s609:/s609:ro \
        -v mh4g-g04:/g04:ro -v "$PWD":/mh4g:ro "$IMG_PC" bash /mh4g/tools/s7_g1_pc.sh "$stage"
    exit 0
fi

W=/w
TREE=/s7/mh4n-src
GAME_SRC=/g04/s1/new/src
RUNNER=$W/build/bin/mh4u_native_runner
mkdir -p "$W/logs"
export PATH=/usr/lib/llvm-19/bin:$PATH PYTHONDONTWRITEBYTECODE=1
TZ=UTC0; export TZ

stage_build() {
    local t0=$SECONDS
    cmake -S "$TREE/native" -B "$W/build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ \
        -DMH4N_TESTS=OFF -DMH4N_APP=OFF ${PC_STDLIB:+-DCMAKE_CXX_FLAGS=-stdlib=$PC_STDLIB -DCMAKE_EXE_LINKER_FLAGS=-stdlib=$PC_STDLIB} > "$W/logs/cmake.log" 2>&1
    cmake --build "$W/build" --target mh4u_native_runner --parallel "$JOBS" > "$W/logs/build.log" 2>&1
    echo "build: $RUNNER, $(stat -c %s "$RUNNER") bytes, $((SECONDS - t0)) s, $(grep -c 'warning:' "$W/logs/build.log" || true) warnings"
}

stage_lib() {
    # the tools of the patched tree (the build reads the runtime headers from there), writable copy
    rm -rf "$W/tools-tree"; mkdir -p "$W/tools-tree"
    cp -a "$TREE/tools" "$W/tools-tree/tools"
    local d=$W/lib/g1-det
    rm -rf "$d"; mkdir -p "$d"
    cp -a "$GAME_SRC" "$d/src"
    # S7-05: the game's geometry shaders as C beside the game's code (4u-native's tools/pica_native.py, from the RomFS of the game
    # folder), so that the renderer's CPU vertex path runs them compiled. The file is made from the game's own code: it stays in this
    # volume (/w/lib), never in the repository. PICA=0 leaves it out (the interpreter only).
    if [ "${PICA:-1}" != 0 ]; then
        python3 -B "$W/tools-tree/tools/pica_native.py" --romfs "${PICA_ROMFS:-/s609/game/romfs.bin}" -o "$d/src/pica_native.c" \
            | tee "$W/logs/pica.log"
    fi
    local t0=$SECONDS
    (cd "$W/tools-tree/tools" && python3 -m recomp.build "$d" --code-library --native --deterministic --opt O1 -j "$JOBS" -o g1-det.so) \
        > "$W/logs/lib.log" 2>&1
    echo "g1-det.so: $(stat -c %s "$d/g1-det.so") bytes, $((SECONDS - t0)) s, sha256 $(sha256sum "$d/g1-det.so" | cut -c1-16)"
    [ -f /s609/lib/g1-b-det/g1-b-det.so ] && echo "S6-09b g1-b-det.so: $(stat -c %s /s609/lib/g1-b-det/g1-b-det.so) bytes, sha256 $(sha256sum /s609/lib/g1-b-det/g1-b-det.so | cut -c1-16)"
}

# the G1 command of S6-09b (docs/testing/s6-09-g1-pc.md, "Opciones de G1"), deterministic, --gpu null by default
g1_run() {  # g1_run <n>
    local n=$1 o=$W/g1/det-$1
    rm -rf "$o" "$W/g1/user-$n"; mkdir -p "$o"
    cp -a /s609/userbase "$W/g1/user-$n"
    local t0=$SECONDS rc
    set +e
    timeout 1800 "$RUNNER" /s609/game --code "$W/lib/g1-det/g1-det.so" --user "$W/g1/user-$n" --frames 1700 \
        --input-file /s609/g1-inputs/G1.txt --trace-svc "$o/svc.txt" --trace-ipc "$o/ipc.txt" --trace-ipc-full \
        --state-trace "$o/state.txt" --observable /s609/g1-inputs/observable.txt --deterministic > "$o/stdout.txt" 2> "$o/stderr.txt"
    rc=$?
    set -e
    echo "det-$n exit=$rc time=$((SECONDS - t0))s" | tee -a "$W/g1/exit.txt"
}

stage_run() {
    rm -rf "$W/g1"; mkdir -p "$W/g1"
    for n in 1 2; do g1_run "$n"; done
}

h8() { tail -n +2 "$1" | sha256sum | cut -c1-8; }   # SHA-256 of everything after the first line (the header carries the date)

stage_compare() {
    local out=$W/g1/summary.txt n o
    {
        echo "== G1 deterministic on the PC, mh4n base (4u-native cd1b36ed + patches-mh4n), 1700 frames, --gpu null (not hardware) =="
        cat "$W/g1/exit.txt"
        for n in 1 2; do
            o=$W/g1/det-$n
            echo "det-$n: $(grep -vc '^#' "$o/svc.txt") svc, $(grep -c '^# thread' "$o/svc.txt") threads, $(grep -vc '^#' "$o/ipc.txt") ipc," \
                "$(grep -vc '^#' "$o/state.txt") state lines; svc $(h8 "$o/svc.txt") ipc $(h8 "$o/ipc.txt") state $(h8 "$o/state.txt")"
        done
        echo "E92 (console and PC of S6-09): svc 083bb72d ipc 221f8e01 state 3263684a"
        cmp -s <(tail -n +2 "$W/g1/det-1/svc.txt") <(tail -n +2 "$W/g1/det-2/svc.txt") && echo "det-1 vs det-2: svc identical after the header" || echo "det-1 vs det-2: svc DIFFER"
        cmp -s <(tail -n +2 "$W/g1/det-1/ipc.txt") <(tail -n +2 "$W/g1/det-2/ipc.txt") && echo "det-1 vs det-2: ipc identical after the header" || echo "det-1 vs det-2: ipc DIFFER"
        cmp -s <(tail -n +2 "$W/g1/det-1/state.txt") <(tail -n +2 "$W/g1/det-2/state.txt") && echo "det-1 vs det-2: state identical after the header" || echo "det-1 vs det-2: state DIFFER"
        local ref=/s609/g1/b-det-1 f
        if [ -d "$ref" ]; then
            for f in svc ipc state; do
                if cmp -s <(tail -n +2 "$ref/$f.txt") <(tail -n +2 "$W/g1/det-1/$f.txt"); then echo "$f: byte-identical to S6-09b b-det-1 after the header"
                else echo "$f: DIFFERS from S6-09b b-det-1; first differing line (diff, 6 lines):"; diff <(tail -n +2 "$ref/$f.txt") <(tail -n +2 "$W/g1/det-1/$f.txt") | head -6 | cut -c1-200; fi
            done
        fi
    } | tee "$out"
}

case "${1:-}" in
    build) stage_build ;;
    lib) stage_lib ;;
    run) stage_run ;;
    compare) stage_compare ;;
esac
