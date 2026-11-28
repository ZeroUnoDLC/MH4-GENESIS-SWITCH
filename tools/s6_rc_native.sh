#!/usr/bin/env bash
# S6-08: the game's recompiled code in RC_NATIVE, checked on the PC (ADR-005, docs/testing/s6-08-rc-native-pc.md).
# Everything runs in Docker, from the MH4 Genesis tree (read-only at /mh4g), the volume mh4g-g04 of G04/E26
# (read-only at /g04: the game's generated C, PRIVATE, it never leaves Docker volumes) and the new
# volume mh4g-s608 (/w), which holds the trees, the builds and the traces. Nothing runs on hardware.
#
#   s6_rc_native.sh prepare     the trees in /w: up (native 4115c4e), main (68251476 + 0004), fused (up + 0001..0005 of S6-07 + 0010..0015)
#                               and fused0010 (up + 0010 only, to measure what 0011 adds)
#   s6_rc_native.sh runner-up   native's runner as upstream has it (dlopen), MH4N_APP=OFF, only that target
#   s6_rc_native.sh svc         svc_test emitted with main + 0004 and built as RC_NATIVE two ways (a: upstream
#                               recomp.h/rc_dll.c, b: the fused header), both run twice on runner-up; outputs
#                               and SVC traces compared
#   s6_rc_native.sh static      svc_test as a static library (RC_STATIC_CODE + RC_PREEMPT_DIRECT) linked into
#                               the runner with 0013-0015; run twice, compared with (a)
#   s6_rc_native.sh game-size   the game's C (/g04/s1/new/src) with devkitA64 and -DRC_NATIVE: sizes, accesses
#   s6_rc_native.sh all         the five, in that order (game-size alone takes 10-25 minutes)
#
# usage, from the root of the MH4 Genesis tree (Git Bash on Windows; MSYS_NO_PATHCONV is set here):
#   JOBS=16 tools/s6_rc_native.sh prepare
# which is, for the stages that use the PC image (Debian 13, clang/lld 19, CMake 3.31, Python 3.13):
#   MSYS_NO_PATHCONV=1 docker run --rm -e INSIDE=1 -e JOBS=16 -v mh4g-s608:/w -v mh4g-g04:/g04:ro \
#     -v "$PWD":/mh4g:ro opensauce04/azahar-build-environment@sha256:b62af13c7c6bf17bb530aa56ce67458f1cfba44379055865af0d12fbd060e2cd \
#     bash /mh4g/tools/s6_rc_native.sh <stage>
# and for game-size, with devkitA64 (GCC 15.2):
#   MSYS_NO_PATHCONV=1 docker run --rm -e INSIDE=1 -e JOBS=16 -v mh4g-s608:/w -v mh4g-g04:/g04:ro \
#     -v "$PWD":/mh4g:ro mh4g-nxvk:a5841f80 bash /mh4g/tools/s6_rc_native.sh game-size
# (the volume mh4g-s608 is created by the first docker run). Logs: /w/logs/<stage>.log; the summary of a stage ends
# in /w/logs/<stage>.txt, which holds numbers and hashes only. JOBS is the compiler parallelism (default 12; game-size
# keeps about 1 GB per job, the Docker VM has 15 GiB). The upstream trees are read from the host checkouts in
# /mh4g/upstream (gitignored; native at 4115c4e, main at 68251476) with `git checkout-index`, which gives LF files
# whatever the host's autocrlf says.
set -euo pipefail

IMG_PC='opensauce04/azahar-build-environment@sha256:b62af13c7c6bf17bb530aa56ce67458f1cfba44379055865af0d12fbd060e2cd'
IMG_NX='mh4g-nxvk:a5841f80'
JOBS=${JOBS:-12}
W=/w
PATCHES=/mh4g/runtime/switch_native/patches
GAME_SRC=/g04/s1/new/src          # the game's C after 0004 (E26): 40 562 functions, 209 files
HYBRID_TEXT=216258320             # E27: .text of the hybrid's ELF with 0004 (whole NRO, not only the game)
HYBRID_ARENA_TEXT=220400000       # E47: the same with the arena (0008), 220.4 MB

if [ -z "${INSIDE:-}" ]; then
    stage=${1:-}
    case "$stage" in
        prepare|runner-up|svc|static|all) image=$IMG_PC ;;
        access) image=$IMG_NX ;;
        game-size) image=$IMG_NX ;;
        *) sed -n '2,32p' "$0"; exit 2 ;;
    esac
    run() {
        MSYS_NO_PATHCONV=1 docker run --rm -e INSIDE=1 -e JOBS="$JOBS" -v mh4g-s608:/w -v mh4g-g04:/g04:ro \
            -v "$PWD":/mh4g:ro "$1" bash /mh4g/tools/s6_rc_native.sh "$2"
    }
    export_trees() {  # the host exports the two upstream checkouts: native's is a worktree whose .git points
                      # at a Windows path, so git cannot read it inside the container
        MSYS_NO_PATHCONV=1 docker run --rm -v mh4g-s608:/w alpine sh -c 'rm -rf /w/up /w/main && mkdir -p /w/up /w/main /w/logs'
        git -c core.autocrlf=false -C upstream/MH4UltimateDC-native archive HEAD |
            MSYS_NO_PATHCONV=1 docker run --rm -i -v mh4g-s608:/w alpine tar -x -C /w/up
        git -c core.autocrlf=false -C upstream/MH4UltimateDC archive HEAD |
            MSYS_NO_PATHCONV=1 docker run --rm -i -v mh4g-s608:/w alpine tar -x -C /w/main
        { echo "native: $(git -C upstream/MH4UltimateDC-native rev-parse HEAD)"
          echo "main:   $(git -C upstream/MH4UltimateDC rev-parse HEAD)"; } |
            MSYS_NO_PATHCONV=1 docker run --rm -i -v mh4g-s608:/w alpine sh -c 'cat > /w/logs/revisions.txt'
    }
    if [ "$stage" = prepare ] || [ "$stage" = all ]; then export_trees; fi
    if [ "$stage" = all ]; then
        for s in prepare runner-up svc static; do run "$IMG_PC" "$s"; done
        run "$IMG_NX" game-size
    else
        run "$image" "$stage"
    fi
    exit 0
fi

mkdir -p "$W/logs"
export PATH=/usr/lib/llvm-19/bin:$PATH

apply() {  # apply <tree> <patch>...
    local tree=$1; shift
    local p f
    for p in "$@"; do
        for f in "$PATCHES"/$p; do   # (the argument is a glob: 0010-*.patch)
            (cd "$tree" && git apply --check "$f" && git apply "$f")
            echo "applied ${f##*/} to $tree"
        done
    done
}

prepare() {
    # $W/up and $W/main were extracted by the host part of this script (git archive: LF files)
    [ -f "$W/up/native/CMakeLists.txt" ] && [ -f "$W/main/tools/recompile.py" ] || { echo "run prepare from the host" >&2; exit 1; }
    rm -rf "$W/fused" "$W/fused0010"
    cat "$W/logs/revisions.txt"
    : > "$W/logs/prepare.txt"
    for f in analysis emit arm thumb insn; do   # before 0004 touches main's emit.py
        cmp -s "$W/up/tools/recomp/$f.py" "$W/main/tools/recomp/$f.py" &&
            echo "tools/recomp/$f.py: identical in native and main (before 0004)" >> "$W/logs/prepare.txt" ||
            echo "tools/recomp/$f.py: DIFFERS" >> "$W/logs/prepare.txt"
    done
    (cd "$W/main" && git apply --check /mh4g/runtime/dekopon/patches/0004-recomp-nzcv-liveness.patch &&
        git apply /mh4g/runtime/dekopon/patches/0004-recomp-nzcv-liveness.patch)
    echo "applied 0004 to main"
    cp -a "$W/up" "$W/fused"
    cp -a "$W/up" "$W/fused0010"
    apply "$W/fused" 000?-*.patch 0010-*.patch 0011-*.patch 0012-*.patch 0013-*.patch 0014-*.patch 0015-*.patch
    apply "$W/fused0010" 0010-*.patch
    {
        echo "recomp.h sha256 (up, main+0004, up+0010, fused):"
        sha256sum "$W"/up/tools/recomp/runtime/recomp.h "$W"/main/tools/recomp/runtime/recomp.h \
            "$W"/fused0010/tools/recomp/runtime/recomp.h "$W"/fused/tools/recomp/runtime/recomp.h
    } >> "$W/logs/prepare.txt"
    cat "$W/logs/prepare.txt"
}

cmake_runner() {  # cmake_runner <native dir> <build dir> [extra cmake args]
    local src=$1 bld=$2; shift 2
    cmake -S "$src" -B "$bld" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang \
        -DCMAKE_CXX_COMPILER=clang++ -DMH4N_TESTS=OFF -DMH4N_APP=OFF "$@"
    cmake --build "$bld" --target mh4u_native_runner --parallel "$JOBS"
}

runner_up() {
    cmake_runner "$W/up/native" "$W/nb-up" 2>&1 | tee "$W/logs/runner-up.log" | tail -n 25
    "$W/nb-up/bin/mh4u_native_runner" --version | tee "$W/logs/runner-up.txt"
}

# svc_test, emitted with main's translator + 0004 (the translator that emitted the game's C)
svc_emit() {
    rm -rf "$W/svc/emit"
    mkdir -p "$W/svc"
    (cd "$W/main" && /g04/venv/bin/python port/tests/build_svc_test.py -o "$W/svc/emit" --program svc_test)
    echo "svc_test emitted: $(cat "$W"/svc/emit/src/*.c | grep -c "RC_TICK") RC_TICK, $(cat "$W"/svc/emit/src/*.c | grep -c "RC_TICKF") RC_TICKF"
}

build_so() {  # build_so <tools dir> <dest dir> <so name>: the code library, RC_NATIVE, O1, like native's tests
    local tools=$1 dest=$2 name=$3
    rm -rf "$dest"; mkdir -p "$dest"
    cp -a "$W/svc/emit/src" "$dest/src"
    (cd "$tools" && python3 -m recomp.build "$dest" --code-library --native --opt O1 -j "$JOBS" -o "$name")
}

# the runner on svc_test: <runner> <lib> <tag> <run no>; leaves $W/svc/<tag>-<n>.{out,trace,err}
run_svc() {
    local runner=$1 lib=$2 tag=$3 n=$4
    rm -rf "$W/svc/user-$tag-$n"
    set +e
    "$runner" "$W/svc/emit/svc_test.elf" --code "$lib" --ms 5000 --user "$W/svc/user-$tag-$n" \
        --trace-svc "$W/svc/$tag-$n.trace" > "$W/svc/$tag-$n.raw" 2> "$W/svc/$tag-$n.err"
    echo "$tag-$n exit=$?" >> "$W/svc/exit.txt"
    set -e
    grep -o 'OutputDebugString:[0-9]*: .*' "$W/svc/$tag-$n.raw" | cut -d' ' -f2- > "$W/svc/$tag-$n.out" || true
}

summarize_svc() {  # summarize_svc <tag>...: lines, hash, SVCs and threads of each run
    local tag f
    for tag in "$@"; do
        for f in "$W"/svc/$tag-*.out; do
            n=${f%.out}; n=${n##*/}
            calls=$(grep -vc '^#' "$W/svc/$n.trace" || true)
            threads=$(grep -v '^#' "$W/svc/$n.trace" | awk '{print $1}' | sort -u | wc -l)
            echo "$n: $(wc -l < "$f") lines, sha256 $(sha256sum "$f" | cut -c1-8), $calls trace lines, $threads threads"
        done
    done
}

svc() {
    [ -x "$W/nb-up/bin/mh4u_native_runner" ] || { echo "run runner-up first" >&2; exit 1; }
    rm -f "$W/svc/exit.txt"
    svc_emit
    cp /mh4g/upstream/MH4UltimateDC-native/port/tests/expected/svc_test.txt "$W/svc/expected.txt" 2>/dev/null ||
        cp "$W/up/port/tests/expected/svc_test.txt" "$W/svc/expected.txt"
    tr -d '\r' < "$W/svc/expected.txt" > "$W/svc/expected.lf"
    build_so "$W/up/tools" "$W/svc/a" svc_a.so      # (a) upstream native's recomp.h and rc_dll.c
    build_so "$W/fused/tools" "$W/svc/b" svc_b.so   # (b) the fused header
    local r=$W/nb-up/bin/mh4u_native_runner
    for n in 1 2; do
        run_svc "$r" "$W/svc/a/svc_a.so" a "$n"
        run_svc "$r" "$W/svc/b/svc_b.so" b "$n"
    done
    compare_svc a b
}

# compare the outputs (exact) and the SVC traces (thread by thread, as upstream's compare_svc_traces.py does)
compare_svc() {  # compare_svc <tag>...
    local out=$W/logs/svc.txt tag n ok=1
    {
        echo "== svc_test on the PC, RC_NATIVE (not hardware) =="
        cat "$W/svc/exit.txt"
        echo "expected: $(wc -l < "$W/svc/expected.lf") lines, sha256 $(sha256sum "$W/svc/expected.lf" | cut -c1-8)"
        summarize_svc "$@"
        for tag in "$@"; do
            for n in 1 2; do
                cmp -s "$W/svc/$tag-$n.out" "$W/svc/expected.lf" && echo "$tag-$n output == expected" ||
                    { echo "$tag-$n output DIFFERS from expected"; ok=0; }
            done
        done
        # every run against the first run of the first tag: same per-thread trace (thread, svc, pc, lr, r0-r3)
        local ref=$1 first=$W/svc/$1-1.trace
        for tag in "$@"; do
            for n in 1 2; do
                [ "$tag-$n" = "$ref-1" ] && continue
                if python3 "$W/up/tools/compare_svc_traces.py" "$first" "$W/svc/$tag-$n.trace" --normalize \
                    --ignore-regs "$W/up/config/native/svc_unused_registers.txt" > "$W/svc/cmp-$tag-$n.txt" 2>&1; then
                    echo "trace $ref-1 vs $tag-$n: identical per thread (compare_svc_traces.py --normalize --ignore-regs svc_unused_registers.txt)"
                else
                    echo "trace $ref-1 vs $tag-$n: DIFFERENT (see cmp-$tag-$n.txt in /w/svc)"; ok=0
                fi
            done
        done
        echo "result: $([ $ok = 1 ] && echo PASS || echo FAIL)"
    } | tee "$out"
}

static_stage() {
    [ -x "$W/nb-up/bin/mh4u_native_runner" ] || { echo "run runner-up first" >&2; exit 1; }
    [ -d "$W/svc/emit/src" ] || { echo "run svc first" >&2; exit 1; }
    local rt=$W/fused/tools/recomp/runtime d=$W/svc/static
    rm -rf "$d" "$W/nb-static"; mkdir -p "$d/obj"
    local flags=(-O1 -fPIC -ffp-contract=off -frounding-math -fno-strict-aliasing -fwrapv -w
                 -DRC_NATIVE -DRC_STATIC_CODE -DRC_PREEMPT_DIRECT "-I$rt" "-I$W/svc/emit/src")
    for f in "$W"/svc/emit/src/*.c "$rt/rc_dll.c"; do
        clang "${flags[@]}" -c "$f" -o "$d/obj/$(basename "$f" .c).o"
    done
    rm -f "$d/libcode.a"; ar rcs "$d/libcode.a" "$d"/obj/*.o
    cmake_runner "$W/fused/native" "$W/nb-static" -DMH4N_STATIC_CODE_LIBRARY="$d/libcode.a" -DMH4N_PREEMPT_DIRECT=ON \
        2>&1 | tee "$W/logs/static.log" | tail -n 25
    { grep -v '^s-' "$W/svc/exit.txt" || true; } > "$W/svc/exit.tmp"; mv "$W/svc/exit.tmp" "$W/svc/exit.txt"
    # --code is still required by Runtime::Boot; with MH4N_STATIC_CODE its value names nothing
    for n in 1 2; do
        run_svc "$W/nb-static/bin/mh4u_native_runner" static s "$n"
    done
    compare_svc a b s
}

game_size() {
    export DEVKITPRO=/opt/devkitpro PATH=/opt/devkitpro/devkitA64/bin:$PATH
    local cc=aarch64-none-elf-gcc size=aarch64-none-elf-size
    [ -d "$GAME_SRC" ] || { echo "$GAME_SRC missing (the mh4g-g04 volume)" >&2; exit 1; }
    "$cc" --version | head -n1
    # the hybrid's flags: the Switch toolchain file's (-march, -mtune, -mtp=soft, PIE) plus CMakeLists.txt's
    local common=(-march=armv8-a+crc+crypto -mtune=cortex-a57 -mtp=soft -fPIE -ffunction-sections -D__SWITCH__
                  -O1 -ffp-contract=off -frounding-math -fno-strict-aliasing -fwrapv -w -fno-lto -std=gnu11)
    # variant: name | runtime dir | defines
    local names=(native native0010 paged)
    declare -A rtdir defs
    rtdir[native]=$W/fused/tools/recomp/runtime
    defs[native]="-DRC_NATIVE -DRC_STATIC_CODE -DRC_PREEMPT_DIRECT"
    rtdir[native0010]=$W/fused0010/tools/recomp/runtime
    defs[native0010]="-DRC_NATIVE"
    rtdir[paged]=$W/main/tools/recomp/runtime
    defs[paged]="-DRC_PAGED -DRC_NO_ARENA"
    local only=${ONLY:-${names[*]}} v
    for v in $only; do
        local od=$W/game-obj-$v log=$W/logs/game-size-$v.log
        rm -rf "$od"; mkdir -p "$od"
        local t0=$SECONDS
        ls "$GAME_SRC"/*.c | xargs -P "$JOBS" -I{} sh -c \
            "f={}; b=\$(basename \$f .c); $cc ${common[*]} ${defs[$v]} -I${rtdir[$v]} -I$GAME_SRC -c \$f -o $od/\$b.o 2> $od/\$b.err || echo FAILED \$b" \
            > "$log" 2>&1
        echo "$v: $(ls "$od"/*.o 2>/dev/null | wc -l) objects, $(grep -c FAILED "$log" || true) failed, $((SECONDS - t0)) s" | tee -a "$W/logs/game-size.txt"
        # warnings/errors only as counts (the messages quote the game's code)
        { cat "$od"/*.err 2>/dev/null | grep -c error || true; } | xargs echo "$v: lines with 'error':" | tee -a "$W/logs/game-size.txt"
    done
    {
        echo "== .text of the game's objects (aarch64-none-elf-size -A, sum of .text*, bytes) =="
        for v in $only; do
            tot=$("$size" -A "$W"/game-obj-$v/*.o | awk '/^\.text/ {s += $2} END {print s}')
            echo "$v: $tot"
        done
        echo "hybrid ELF .text (E27, whole NRO): $HYBRID_TEXT; with the arena (E47): $HYBRID_ARENA_TEXT"
    } | tee -a "$W/logs/game-size.txt"
    access_shapes
}

# counts only: how many instructions a memory access takes, in one hot function (f_0068fbd0 of E26) and in the
# whole file around it; the text of the code is never printed
access_shapes() {
    local objdump=aarch64-none-elf-objdump v f=f00680000
    {
        echo "== accesses in $f.o (instruction counts only) =="
        for v in ${ONLY:-native native0010 paged}; do
            [ -f "$W/game-obj-$v/$f.o" ] || continue
            "$objdump" -d --no-show-raw-insn "$W/game-obj-$v/$f.o" > "$W/logs/dis-$v.txt"
            local total uxtw
            total=$(grep -cE '^\s+[0-9a-f]+:\s' "$W/logs/dis-$v.txt")
            uxtw=$(grep -cE '(ldr|str)[bh]?\s+[wx][0-9]+, \[x[0-9]+, w[0-9]+, uxtw' "$W/logs/dis-$v.txt")
            echo "$v: $total instructions, $uxtw loads/stores of the form [xBase, wAddr, uxtw]"
            # the sample function: instruction count and the access forms inside it
            awk '/^[0-9a-f]+ <(\.text\.)?f_0068fbd0>:/ {on=1; next} /^[0-9a-f]+ </ {on=0} on && /^[ \t]+[0-9a-f]+:/' \
                "$W/logs/dis-$v.txt" > "$W/logs/fn-$v.txt"
            echo "  f_0068fbd0: $(wc -l < "$W/logs/fn-$v.txt") instructions, $(grep -cE 'uxtw' "$W/logs/fn-$v.txt") with uxtw, $(grep -cE '\b(b|b\.[a-z]+|cbz|cbnz|tbz|tbnz)\s' "$W/logs/fn-$v.txt") branches"
        done
    } | tee -a "$W/logs/game-size.txt"
}

case "${1:-}" in
    prepare) prepare ;;
    runner-up) runner_up ;;
    svc) svc ;;
    static) static_stage ;;
    game-size) game_size ;;
    access) export PATH=/opt/devkitpro/devkitA64/bin:$PATH; access_shapes ;;
    *) echo "unknown stage" >&2; exit 2 ;;
esac
