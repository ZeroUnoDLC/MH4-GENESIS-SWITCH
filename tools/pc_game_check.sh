#!/usr/bin/env bash
# PC check of a code library with the game: the protocol of E20, as a script (S2-14).
#
# Runs upstream's mh4u_runner (E10, volume mh4g-g04) twice from fresh user folders, with
# --cpu recomp and the code library given, and with --cpu jit, the same presses and periodic
# screenshots, then compares the normalised logs (tests/test_port.py's _normalized_log) and
# counts the pixels that differ in each pair of screenshots. Runs in the E10 image with the
# director's dumps mounted read-only; their names come from the environment, never from Git:
#
#   docker run --rm -v mh4g-g04:/work -v "<dumps dir>:/dump:ro" -v "<repo>:/mh4g:ro" \
#     -e ROM=/dump/<base> -e UPDATE=/dump/<update .cia> -e CODE=/work/<lib>.so -e OUT=/work/<dir> \
#     <E10 image> bash /mh4g/tools/pc_game_check.sh
#
# Optional: MS (emulated ms, default 60000), INPUT (default A every 6 s from 3 s: title, then
# character creation), SHOT_EVERY (default 6000).
set -euo pipefail

: "${ROM:?base game}" "${UPDATE:?update .cia}" "${CODE:?code library}" "${OUT:?work dir}"
MS=${MS:-60000}
SHOT_EVERY=${SHOT_EVERY:-6000}
if [ -z "${INPUT:-}" ]; then
    INPUT=$(seq 3000 6000 $((MS - 1)) | sed 's/$/:A/' | paste -sd,)
fi
RUNNER=$(find /work/build -type f -name mh4u_runner -perm -u+x | head -1)
rm -rf "$OUT" && mkdir -p "$OUT"
echo "runner: $RUNNER"
echo "input: $INPUT"
for cpu in recomp jit; do
    mkdir -p "$OUT/$cpu/user" "$OUT/$cpu/shots"
    args=("$ROM" --cpu "$cpu" --ms "$MS" --user "$OUT/$cpu/user" --install "$UPDATE" --log "*:Info"
          --input "$INPUT" --shots "$OUT/$cpu/shots" --shot-every "$SHOT_EVERY" --draw-window 500)
    if [ "$cpu" = recomp ]; then
        args+=(--code "$CODE")
    fi
    t0=$(date +%s)
    set +e
    timeout 3600 "$RUNNER" "${args[@]}" > "$OUT/$cpu/log.txt" 2>&1
    echo "$cpu: exit $? in $(( $(date +%s) - t0 ))s"
    set -e
done
L="$OUT/recomp/log.txt"
echo "recomp: crc mismatch $(grep -c 'is not the code that was recompiled' "$L" || true)," \
     "interpreted $(grep -o 'interpreting [0-9A-F]\{8\}' "$L" | sort -u | wc -l)," \
     "failures $(grep -c 'recompiled code:' "$L" || true)"
/work/venv/bin/python - "$OUT" <<'EOF'
import os, re, sys
sys.path.insert(0, "/work/mh4u/tests")
from test_port import _normalized_log  # noqa: E402

out = sys.argv[1]
logs = {cpu: _normalized_log(open(os.path.join(out, cpu, "log.txt"), errors="replace").read(),
                             os.path.join(out, cpu, "user")) for cpu in ("recomp", "jit")}
same = logs["recomp"] == logs["jit"]
print(f"normalized log lines: recomp {len(logs['recomp'])}, jit {len(logs['jit'])}: "
      f"{'IDENTICAL' if same else 'DIFFERENT'}")
if not same:
    for i, (a, b) in enumerate(zip(logs["recomp"], logs["jit"])):
        if a != b:
            print(f"  first difference, line {i}:\n    recomp: {a}\n    jit:    {b}")
            break


def ppm(path):
    data = open(path, "rb").read()
    parts = data.split(maxsplit=4)
    w, h = int(parts[1]), int(parts[2])
    return w, h, parts[4][-w * h * 3:]


shots = sorted(n for n in os.listdir(os.path.join(out, "recomp", "shots")) if n.endswith(".ppm"))
for name in shots:
    other = os.path.join(out, "jit", "shots", name)
    if not os.path.exists(other):
        print(f"  {name}: missing on jit")
        continue
    w, h, a = ppm(os.path.join(out, "recomp", "shots", name))
    _, _, b = ppm(other)
    diff = sum(1 for i in range(0, len(a), 3) if a[i:i + 3] != b[i:i + 3])
    print(f"  {name}: {diff} of {w * h} pixels differ")
EOF
