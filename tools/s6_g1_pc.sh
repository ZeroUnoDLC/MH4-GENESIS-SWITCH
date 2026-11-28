#!/usr/bin/env bash
# S6-09b: the G1 reference on the PC for the console run of S6-09 (docs/testing/s6-09-g1-pc.md).
# Everything runs in Docker or on the host's copy of a volume; nothing on hardware. Needs the volumes
# mh4g-s608 (S6-08: upstream trees /w/up, /w/fused and the runner /w/nb-up; read-only here, at /s608),
# mh4g-g04 (the game's generated C, PRIVATE, read-only at /g04) and the new mh4g-s609 (/w here).
# The director's dumps are mounted read-only; their names come from the environment, never from Git:
#
#   export DUMP_DIR="<folder with the dumps>" BASE_NAME="<base file name>" UPDATE_NAME="<update .cia name>"
#   tools/s6_g1_pc.sh game       # prepare_game.py -> /w/game (volume mh4g-s609)
#   tools/s6_g1_pc.sh sd         # host: copy /w/game and G1's inputs to artifacts/S6-09-20261128/sd and write MANIFEST.sha256
#   JOBS=14 tools/s6_g1_pc.sh libs   # the game's C as RC_NATIVE code libraries: a/b x det/rt (4 builds, ~10 min each)
#   tools/s6_g1_pc.sh userbase   # one run that makes the user folder's config savegame (random console ID, kept)
#   tools/s6_g1_pc.sh run        # G1, 2 runs from a fresh copy of the user folder, per variant (8 runs)
#   tools/s6_g1_pc.sh compare    # traces compared with upstream's tools; summary in /w/g1/summary.txt
#   tools/s6_g1_pc.sh compare-rt # the real-time runs with the fallback rules, and the perf-log percentiles (summary-rt.txt)
#   tools/s6_g1_pc.sh all        # game, libs, userbase, run, compare, then sd
#
# usage from the root of the MH4 Genesis tree (Git Bash; MSYS_NO_PATHCONV is set here). The inside of a stage is
#   MSYS_NO_PATHCONV=1 docker run --rm -e INSIDE=1 -e JOBS=14 -v mh4g-s609:/w -v mh4g-s608:/s608:ro -v mh4g-g04:/g04:ro \
#     -v "$PWD":/mh4g:ro [-v "$DUMP_DIR":/dump:ro -e BASE=/dump/$BASE_NAME -e UPDATE=/dump/$UPDATE_NAME] \
#     opensauce04/azahar-build-environment@sha256:b62af13c7c6bf17bb530aa56ce67458f1cfba44379055865af0d12fbd060e2cd \
#     bash /mh4g/tools/s6_g1_pc.sh <stage>
# Logs: /w/logs/<stage>.log. The summary holds counts and SHA-256 only, no title data.
#
# G1 on the PC (the options the console uses too): see "Opciones de G1" in docs/testing/s6-09-g1-pc.md.
set -euo pipefail

IMG_PC='opensauce04/azahar-build-environment@sha256:b62af13c7c6bf17bb530aa56ce67458f1cfba44379055865af0d12fbd060e2cd'
JOBS=${JOBS:-14}
W=/w
UP=/s608/up                     # native 4115c4e, as exported by S6-08 (read-only)
GAME_SRC=/g04/s1/new/src        # the game's generated C (E26), private
RUNNER=/s608/nb-up/bin/mh4u_native_runner   # native's runner as upstream has it (S6-08), no image
OUT_SD=artifacts/S6-09-20261128/sd

if [ -z "${INSIDE:-}" ]; then
    stage=${1:-}
    run() {  # run <stage> [extra docker args]
        local s=$1; shift
        MSYS_NO_PATHCONV=1 docker run --rm -e INSIDE=1 -e JOBS="$JOBS" -v mh4g-s609:/w -v mh4g-s608:/s608:ro \
            -v mh4g-g04:/g04:ro -v "$PWD":/mh4g:ro "$@" "$IMG_PC" bash /mh4g/tools/s6_g1_pc.sh "$s"
    }
    host_sd() {
        local d=$OUT_SD/switch/mh4g/native
        rm -rf "$d"; mkdir -p "$d/game" "$d/g1"
        MSYS_NO_PATHCONV=1 docker run --rm -v mh4g-s609:/w:ro alpine tar -c -C /w/game . | tar -x -C "$d/game"
        MSYS_NO_PATHCONV=1 docker run --rm -v mh4g-s609:/w:ro alpine tar -c -C /w/g1-inputs . | tar -x -C "$d/g1"
        MSYS_NO_PATHCONV=1 docker run --rm -v mh4g-s609:/w:ro alpine tar -c -C /w userbase | tar -x -C "$d"
        (cd "$OUT_SD" && find switch -type f | LC_ALL=C sort | xargs sha256sum > MANIFEST.sha256)
        echo "sizes (bytes):"; (cd "$d" && find . -type f -printf '%s %p\n' | sort -k2)
        echo "total: $(cd "$d" && find . -type f -printf '%s\n' | awk '{s += $1} END {print s}') bytes"
    }
    case "$stage" in
        game)
            : "${DUMP_DIR:?}" "${BASE_NAME:?}" "${UPDATE_NAME:?}"
            run game -v "$DUMP_DIR":/dump:ro -e BASE="/dump/$BASE_NAME" -e UPDATE="/dump/$UPDATE_NAME" ;;
        sd) host_sd ;;
        libs|userbase|run|compare|compare-rt) run "$stage" ;;
        all)
            : "${DUMP_DIR:?}" "${BASE_NAME:?}" "${UPDATE_NAME:?}"
            run game -v "$DUMP_DIR":/dump:ro -e BASE="/dump/$BASE_NAME" -e UPDATE="/dump/$UPDATE_NAME"
            for s in libs userbase run compare compare-rt; do run "$s"; done
            host_sd ;;
        *) sed -n '2,24p' "$0"; exit 2 ;;
    esac
    exit 0
fi

mkdir -p "$W/logs"
export PATH=/usr/lib/llvm-19/bin:$PATH PYTHONDONTWRITEBYTECODE=1
TZ=UTC0; export TZ
VARIANTS="a-det b-det a-rt b-rt"   # a: upstream's recomp.h/rc_dll.c + 0010 only (the 0004 contract: RC_TICKF, flags); b: the fused header (0010-0012); det: RC_NATIVE_DETERMINISTIC (rc_build_mode 2); rt: real time (mode 1)

stage_game() {
    python3 -B "$UP/tools/native/prepare_game.py" --base "$BASE" --update "$UPDATE" -o "$W/game" |
        sed -e "s#$BASE#<base>#g" -e "s#$UPDATE#<update>#g"
    # info.txt names the input files and the runner does not read it: it stays in the volume, outside the folder the SD gets
    mv "$W/game/info.txt" "$W/game-info.txt"
    mkdir -p "$W/g1-inputs"
    cp "$UP/tools/native/golden/G1.txt" "$UP/config/native/observable.txt" "$W/g1-inputs/"
    ls -l "$W/game" | awk 'NR > 1 {print $5, $9}'
    echo "total: $(cat "$W"/game/* | wc -c) bytes; largest: $(ls -lS "$W/game" | awk 'NR == 2 {print $5}') (FAT32 limit 4294967295)"
}

build_so() {  # build_so <tools dir> <name> [--deterministic]
    local tools=$1 name=$2; shift 2
    local d=$W/lib/$name
    rm -rf "$d"; mkdir -p "$d"
    cp -a "$GAME_SRC" "$d/src"
    local t0=$SECONDS
    (cd "$tools" && python3 -m recomp.build "$d" --code-library --native "$@" --opt O1 -j "$JOBS" -o "$name.so")
    echo "$name: $(stat -c %s "$d/$name.so") bytes, $((SECONDS - t0)) s, sha256 $(sha256sum "$d/$name.so" | cut -c1-16)"
}

stage_libs() {
    # trees with writable tools/ (the build reads the runtime headers from there): fused0010 (a) and fused (b) of S6-08.
    # Upstream's own recomp.h cannot compile the game's C: it has no RC_TICKF (the macro of 0004's liveness, 3654 uses)
    for t in fused0010 fused; do
        rm -rf "$W/tree-$t"; mkdir -p "$W/tree-$t"
        cp -a "/s608/$t/tools" "$W/tree-$t/tools"
    done
    : > "$W/logs/libs.txt"
    for v in $VARIANTS; do
        local tree=fused0010 det=()
        [ "${v%%-*}" = b ] && tree=fused
        [ "${v##*-}" = det ] && det=(--deterministic)
        build_so "$W/tree-$tree/tools" "g1-$v" "${det[@]}" | tee -a "$W/logs/libs.txt"
    done
}

# the G1 command: the options golden.py gives a candidate runner, plus the deterministic flag where the variant has it
g1_run() {  # g1_run <variant> <n>
    local v=$1 n=$2 o=$W/g1/$1-$2
    rm -rf "$o" "$W/g1/user-$v-$n"; mkdir -p "$o"
    cp -a "$W/userbase" "$W/g1/user-$v-$n"
    local args=("$W/game" --code "$W/lib/g1-$v/g1-$v.so" --user "$W/g1/user-$v-$n" --frames 1700
                --input-file "$W/g1-inputs/G1.txt" --trace-svc "$o/svc.txt" --trace-ipc "$o/ipc.txt" --trace-ipc-full
                --state-trace "$o/state.txt" --observable "$W/g1-inputs/observable.txt" --perf-log "$o/perf.csv")
    [ "${v##*-}" = det ] && args+=(--deterministic)
    local t0=$SECONDS
    set +e
    timeout 1800 "$RUNNER" "${args[@]}" > "$o/stdout.txt" 2> "$o/stderr.txt"
    local rc=$?
    set -e
    echo "$v-$n exit=$rc time=$((SECONDS - t0))s" | tee -a "$W/g1/exit.txt"
}

stage_userbase() {
    rm -rf "$W/userbase"; mkdir -p "$W/userbase"
    # one short run makes the config savegame (random console ID, D37); every G1 run starts from a copy of this folder
    "$RUNNER" "$W/game" --code "$W/lib/g1-a-det/g1-a-det.so" --user "$W/userbase" --frames 3 --deterministic \
        > "$W/logs/userbase.out" 2>&1 || true
    find "$W/userbase" -type f | sed "s#$W/##" | sort | tee "$W/logs/userbase.txt"
}

stage_run() {
    rm -rf "$W/g1"; mkdir -p "$W/g1"
    for v in $VARIANTS; do
        for n in 1 2; do g1_run "$v" "$n"; done
    done
}

# a run's lines, thread count and SVC count: numbers only
summ() {  # summ <variant-n>
    local o=$W/g1/$1
    local calls threads ipc frames
    calls=$(grep -vc '^#' "$o/svc.txt" || true)
    threads=$(grep -c '^# thread' "$o/svc.txt" || true)
    ipc=$(grep -vc '^#' "$o/ipc.txt" || true)
    frames=$(grep -vc '^#' "$o/state.txt" || true)
    echo "$1: $calls svc, $threads threads, $ipc ipc, $frames state lines; svc sha256(no header) $(tail -n +2 "$o/svc.txt" | sha256sum | cut -c1-8)"
}

stage_compare() {
    local out=$W/g1/summary.txt T=$UP/tools ok=1 v n ref
    {
        echo "== G1 on the PC, native runner at 4115c4e, 1700 frames, 4 variants x 2 runs (not hardware) =="
        cat "$W/g1/exit.txt"
        for v in $VARIANTS; do for n in 1 2; do summ "$v-$n"; done; done
        for v in $VARIANTS; do
            local det=0; [ "${v##*-}" = det ] && det=1
            # the runs of a variant against its first; the det runs also against a-det-1; the rt runs against a-rt-1
            ref=${v}-1
            [ "$det" = 1 ] && base=a-det-1 || base=a-rt-1
            for n in 1 2; do
                local c=$v-$n
                for r in $ref $base; do
                    [ "$c" = "$r" ] && continue
                    local ign=(); [ "$det" = 0 ] && ign=(--ignore-regs "$UP/config/native/svc_unused_registers.txt")
                    if python3 -B "$T/compare_svc_traces.py" "$W/g1/$r/svc.txt" "$W/g1/$c/svc.txt" --normalize "${ign[@]}" \
                        > "$W/g1/cmp-svc-$r-$c.txt" 2>&1; then echo "svc  $r vs $c: identical per thread (--normalize${ign:+ --ignore-regs})"
                    else echo "svc  $r vs $c: DIFFERENT (cmp-svc-$r-$c.txt)"; ok=0; fi
                    if [ "$det" = 1 ]; then
                        if python3 -B "$T/compare_svc_traces.py" "$W/g1/$r/svc.txt" "$W/g1/$c/svc.txt" --normalize --outputs \
                            > "$W/g1/cmp-svco-$r-$c.txt" 2>&1; then echo "svc  $r vs $c: identical per thread with --outputs, no ignore list"
                        else echo "svc  $r vs $c: DIFFERENT with --outputs (cmp-svco-$r-$c.txt)"; ok=0; fi
                        cmp -s <(tail -n +2 "$W/g1/$r/svc.txt") <(tail -n +2 "$W/g1/$c/svc.txt") &&
                            echo "svc  $r vs $c: byte-identical apart from the header" || echo "svc  $r vs $c: bytes differ (ticks, order)"
                        cmp -s <(tail -n +2 "$W/g1/$r/ipc.txt") <(tail -n +2 "$W/g1/$c/ipc.txt") &&
                            echo "ipc  $r vs $c: byte-identical apart from the header" || echo "ipc  $r vs $c: bytes differ"
                    fi
                    if python3 -B "$T/compare_ipc_traces.py" "$W/g1/$r/ipc.txt" "$W/g1/$c/ipc.txt" --strict \
                        > "$W/g1/cmp-ipc-$r-$c.txt" 2>&1; then echo "ipc  $r vs $c: identical (compare_ipc_traces.py --strict)"
                    else echo "ipc  $r vs $c: DIFFERENT (cmp-ipc-$r-$c.txt)"; ok=0; fi
                    if python3 -B "$T/native/state_diff.py" "$W/g1/$r/state.txt" "$W/g1/$c/state.txt" --observable "$W/g1-inputs/observable.txt" \
                        --tolerance 0 > "$W/g1/cmp-state-$r-$c.txt" 2>&1; then echo "state $r vs $c: identical (state_diff.py --tolerance 0)"
                    else echo "state $r vs $c: DIFFERENT (cmp-state-$r-$c.txt)"; ok=0; fi
                done
            done
        done
        # a (upstream header) against b (fused header), same mode
        for m in det rt; do
            for n in 1 2; do
                python3 -B "$T/compare_svc_traces.py" "$W/g1/a-$m-1/svc.txt" "$W/g1/b-$m-$n/svc.txt" --normalize \
                    $([ $m = rt ] && echo --ignore-regs "$UP/config/native/svc_unused_registers.txt") > "$W/g1/cmp-ab-$m-$n.txt" 2>&1 &&
                    echo "svc  a-$m-1 vs b-$m-$n: identical per thread" || echo "svc  a-$m-1 vs b-$m-$n: DIFFERENT (cmp-ab-$m-$n.txt)"
            done
        done
        echo "result: $([ $ok = 1 ] && echo PASS || echo 'see DIFFERENT lines')"
    } | tee "$out"
}

# the real-time runs (mode 1) are not repeatable by design (the game clock follows the host): compare them with the
# fallback rules golden.py has for two runs of one backend (--collapse-polling) and the ipc flags of its native profile,
# and print the per-frame numbers --perf-log gives (tools/native/perf_report.py: p50, p95, p99, max)
stage_compare_rt() {
    local T=$UP/tools C=$UP/config/native out=$W/g1/summary-rt.txt a b
    {
        echo "== G1, real-time runs (rc_build_mode 1): fallback comparisons =="
        for pair in "a-rt-1 a-rt-2" "b-rt-1 b-rt-2" "a-rt-1 b-rt-1" "a-rt-2 b-rt-2"; do
            set -- $pair; a=$1; b=$2
            python3 -B "$T/compare_svc_traces.py" "$W/g1/$a/svc.txt" "$W/g1/$b/svc.txt" --normalize --outputs                 --collapse-polling "$C/svc_polling.txt" > "$W/g1/cmp-rt-svc-$a-$b.txt" 2>&1 &&
                echo "svc  $a vs $b: identical per thread (--normalize --outputs --collapse-polling)" ||
                echo "svc  $a vs $b: DIFFERENT with --collapse-polling (cmp-rt-svc-$a-$b.txt)"
            python3 -B "$T/compare_ipc_traces.py" "$W/g1/$a/ipc.txt" "$W/g1/$b/ipc.txt" --ignore "$C/ipc_time_dependent.txt"                 --fs-reads-multiset --max-surplus 16 --fs-reads-coalesce --fs-reads-prefix                 --fs-write-mask "$C/fs_write_masks.txt" --fs-write-mask-session G1 > "$W/g1/cmp-rt-ipc-$a-$b.txt" 2>&1 &&
                echo "ipc  $a vs $b: identical (ignore list, reads as multiset, native profile flags)" ||
                echo "ipc  $a vs $b: DIFFERENT (cmp-rt-ipc-$a-$b.txt)"
        done
        for v in a-det-1 a-rt-1 a-rt-2 b-rt-1 b-rt-2; do
            echo "-- perf $v (perf_report.py; the det run's clock is cycles, not host time)"
            python3 -B "$T/native/perf_report.py" "$W/g1/$v/perf.csv" 2>&1 | head -24 || true
        done
    } | tee "$out"
}

case "${1:-}" in
    game) stage_game ;;
    libs) stage_libs ;;
    userbase) stage_userbase ;;
    run) stage_run ;;
    compare) stage_compare ;;
    compare-rt) stage_compare_rt ;;
    *) echo "unknown stage" >&2; exit 2 ;;
esac
