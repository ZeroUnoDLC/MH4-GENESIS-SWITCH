#!/usr/bin/env bash
# S7-05: a summary of the native runner's console logs (nxlink -s), from their `view:` and `AUDIO` lines, over a window of game frames.
# bash and awk only (Git Bash on Windows). It only reads the logs, which are private (artifacts/): do not copy its output of a
# log's own lines into the repository.
#
#   tools/s7_console_summary.sh [--from FRAME] [--to FRAME] LOG...     # default: from game frame 2400 to the end (the village of G2)
#
# What it gives for each log, and how (the formulas of E104):
#   - the options that change what is measured (--shots, --screens-zero-copy, --render-thread, --scale), from the `args:` line, and
#     the audio's target (from its own line: its default changed in patch 0060). The EFFECTIVE values of the last two, since patch
#     0064 turned them on by default on Horizon and the `args:` line no longer says so: render-thread is on when the log has the
#     renderer's line "the renderer runs on its own thread" (old logs too), else what the args say (absent: off); screens-zero-copy
#     is the one the line "screens zero-copy: on|off (...)" states when the log has it, else the args' (absent: off, the old
#     default). (0071) The EFFECTIVE bottom-1x (--gpu-bottom-1x) too: the value the renderer's line "gpu bottom 1x: on|off (why)" states
#     when the log has it (patch 0071 made it on by default on Horizon with the bottom screen at 1x or less), else the args' (absent:
#     off, the old default); shown as ", bottom-1x=on" only when on, so the logs where it is off print what they printed before.
#     After the logs, for each pair: what differs among
#     those and "other" (the rest of the `args:` line, such as the route or --pipeline-wait). A pair that differs in more than one
#     does not compare one change. The NRO is NOT in the logs, nor is how warm the pipeline cache was: check both by hand;
#   - the game's frames a second: the frames between the window's first and last `view:` lines over their time, and the p5, p50
#     and p95 of the lines' own rates (of each second);
#   - the GPU's milliseconds a frame, p50 and p95. NROs before patch 0062 have no gpu_ns_per_tick field and take NVK's tick as 1 ns:
#     their times are RAW, and here also come multiplied by 1.6276 (614.4 MHz, E51 and E104; not measured in those runs). With the
#     field they are already in the period it says and are never multiplied;
#   - presented and dropped pictures a second, and the CPU of each thread and the clocks when the lines have them;
#   - the audio's underruns, overflows and dropped frames INSIDE the window: between the last AUDIO line at or before its start and
#     the last one in it (it says which). Nothing when no AUDIO line is there before it;
#   - the end lines of the run, labelled WHOLE RUN: they include the boot and the loads, so they are not the window's;
#   - S7-05 (0065): when the log has the renderer's `counters sum:` lines (the NRO run with `--env MH4N_GPU_COUNTERS=N`: one line
#     every N top-screen VBlanks with the SUMS of the renderer's per-frame counters over those VBlanks, and the game frames they
#     took), the ones whose `frame=` is inside the window: each summed timer in ms per game frame (the total over the total frames
#     of those lines), the biggest first, the main counts per game frame, and how many lines and frames they cover. Gauges are
#     not in the sums (levels such as targets_mb), and the lines before 0065's NRO have none. A log with no such lines prints
#     exactly what it did before. The variables of `--env` (not in the `args:` line) are one more option, "env", all together.
# A run with --shots disturbs its own timing and audio (E104): it is said, and such logs are not for measuring.
set -euo pipefail

from=2400 to=999999999 logs=()
while [ $# -gt 0 ]; do
    case "$1" in
        --from) from=${2:?--from FRAME}; shift 2 ;;
        --to) to=${2:?--to FRAME}; shift 2 ;;
        -h|--help) sed -n '2,35p' "$0"; exit 0 ;;
        -*) echo "unknown option $1" >&2; exit 2 ;;
        *) logs+=("$1"); shift ;;
    esac
done
[ ${#logs[@]} -gt 0 ] || { sed -n '2,35p' "$0"; exit 2; }
for f in "${logs[@]}"; do [ -r "$f" ] || { echo "cannot read $f" >&2; exit 2; }; done
case "$from$to" in *[!0-9]*) echo "--from and --to take game frame numbers" >&2; exit 2 ;; esac

awk -v from="$from" -v to="$to" '
function name_of(path,  n, parts) { gsub(/\\/, "/", path); n = split(path, parts, "/"); sub(/\.(log|txt)$/, "", parts[n]); return parts[n] }

# the number after "key=" in the line, or "" (n/a, or no such key)
function field(line, key,  at, rest) {
    at = index(line, key "=")
    if (!at) return ""
    rest = substr(line, at + length(key) + 1)
    return match(rest, /^[+-]?[0-9]+(\.[0-9]+)?/) ? substr(rest, RSTART, RLENGTH) + 0 : ""
}

# adds a value to a list of this log (list names: fps gpu sched render)
function add(list, value) { count[f, list]++; values[f, list, count[f, list]] = value }

# sorts the list of log i into s[1..n] and returns n
function sorted(i, list,  n, j, k, v) {
    n = count[i, list] + 0
    for (j = 1; j <= n; j++) {
        v = values[i, list, j]
        for (k = j - 1; k >= 1 && s[k] > v; k--) s[k + 1] = s[k]
        s[k + 1] = v
    }
    return n
}
function p5(n) { return s[int(n * 0.05) + 1] }
function p50(n) { return s[int((n + 1) / 2)] }
function p95(n,  k) { k = int(n * 0.95); return s[k < 1 ? 1 : k] }

function option_of(i, key) { return (i SUBSEP key) in option ? option[i, key] : "?" }
function range(i, key) { return (i SUBSEP key "_min") in clock ? sprintf("%.1f to %.1f", clock[i, key "_min"], clock[i, key "_max"]) : "n/a" }
function span(i, key, value) {
    if (!((i SUBSEP key "_min") in clock) || value < clock[i, key "_min"]) clock[i, key "_min"] = value
    if (!((i SUBSEP key "_max") in clock) || value > clock[i, key "_max"]) clock[i, key "_max"] = value
}

FNR == 1 { f++; name[f] = name_of(FILENAME) }
{ sub(/\r$/, "") }

/mh4n-switch: args: / {
    args = " " substr($0, index($0, "args: ") + 6) " "
    option[f, "shots"] = index(args, " --shots ") ? "yes" : "no"
    option[f, "zero-copy"] = match(args, / --screens-zero-copy [a-z]+ /) ? substr(args, RSTART + 21, RLENGTH - 22) : "off"
    option[f, "render-thread"] = match(args, / --render-thread [a-z]+ /) ? substr(args, RSTART + 17, RLENGTH - 18) : "off"
    option[f, "scale"] = match(args, / --scale [0-9]+ /) ? substr(args, RSTART + 9, RLENGTH - 10) : "1"
    option[f, "bottom-1x"] = (match(args, / --gpu-bottom-1x [a-z0-9]+ /) && substr(args, RSTART + 17, RLENGTH - 18) ~ /^(on|1|true|yes)$/) ? "on" : "off"
    other = args
    gsub(/ --(shots|shot-every|screens-zero-copy|render-thread|render-queue|scale|audio-latency|audio-record|gpu-bottom-1x) [^ ]+/, "", other)
    option[f, "other"] = other
}

# (0064) the effective values, which the `args:` line does not say when they are the default: the own line of the renderer when it runs
# on its own thread, and the zero-copy line (kept apart from the args: the order of the lines in a log is not relied on)
/the renderer runs on its own thread/ { thread_line[f] = 1 }
/screens zero-copy: (on|off)/ { match($0, /screens zero-copy: (on|off)/); zero_copy_line[f] = substr($0, RSTART + 19, RLENGTH - 19) }
# (0071) the effective bottom-1x: the one line the renderer logs at its start ("gpu bottom 1x: on (the default on Horizon: ..."), which is the
# only place that says it when the option was not given and the default on Horizon decided
/gpu bottom 1x: (on|off)/ { match($0, /gpu bottom 1x: (on|off)/); bottom_line[f] = substr($0, RSTART + 15, RLENGTH - 15) }

/stream sink: target [0-9]+ ms/ { match($0, /target [0-9]+ ms/); option[f, "audio-target"] = substr($0, RSTART + 7, RLENGTH - 7) }

# (0065) the variables `--env` set: the entry takes them out of the `args:` line, and its own lines are their record
/mh4n-switch: env MH4N_[A-Za-z0-9_]+=/ { e = substr($0, index($0, "env MH4N_") + 4); env_line[f] = env_line[f] (env_line[f] == "" ? "" : " ") e }

/^view: t=/ {
    frame = $6 + 0
    if (frame < from || frame > to) next
    t = substr($2, 3) + 0
    if (!(f in lines)) { t_first[f] = t; frame_first[f] = frame }
    lines[f]++; t_last[f] = t; frame_last[f] = frame
    add("fps", $8 + 0)
    presented[f] += substr($10, 2) + 0
    for (i = 11; i <= NF; i++) {
        if ($i == "dropped") dropped[f] += substr($(i + 1), 2) + 0
        if ($i == "GPU" && $(i + 2) == "ms/frame,") add("gpu", $(i + 1) + 0)
    }
    if (index($0, "gpu_ns_per_tick=")) {
        with_period[f]++
        period = field($0, "gpu_ns_per_tick")
        if (period != "") { if (!((f SUBSEP "p") in used)) used[f, "p"] = period; else if (used[f, "p"] != period) mixed[f] = 1 }
    }
    v = field($0, "sched_cpu"); if (v != "") add("sched", v)
    v = field($0, "render_cpu"); if (v != "") add("render", v)
    if (match($0, /clk=[0-9.]+\/[0-9.]+\/[0-9.]+ MHz/)) {
        split(substr($0, RSTART + 4, RLENGTH - 8), mhz, "/")
        span(f, "cpu", mhz[1] + 0); span(f, "gpu", mhz[2] + 0); span(f, "mem", mhz[3] + 0)
    }
    dsp_lines = split("dry refill loop again", dsp_names, " ")
    for (i = 1; i <= dsp_lines; i++) { v = field($0, "dsp_" dsp_names[i]); if (v != "") { dsp[f, dsp_names[i]] += v; has_dsp[f] = 1 } }
    next
}

/^AUDIO f=[0-9]+ / {
    frame = field($0, "f")
    if (frame <= from) { base_frame[f] = frame; base_line[f] = $0 }
    if (frame >= from && frame <= to) { end_frame[f] = frame; end_line[f] = $0 }
}

# (0065) the renderer'"'"'s sums: "counters sum: vblanks=60 frames=+22 frame=2412 through=1200 draw_us=... native_draws=..." (display_mem.cpp).
# One line is the sums of the counters of EVERY top-screen VBlank of its group, so the totals over lines are totals of the window (the
# `vblank N:` lines next to them are one VBlank in N: a sample, not used here). In the window when its own `frame=` is.
/counters sum: vblanks=[0-9]+ / {
    sum_rest = substr($0, index($0, "counters sum: ") + 14)
    sum_n = split(sum_rest, sum_kv, " ")
    sum_frame = -1
    for (k = 1; k <= sum_n; k++) if (sum_kv[k] ~ /^frame=[0-9]+$/) sum_frame = substr(sum_kv[k], 7) + 0
    if (sum_frame < from || sum_frame > to) next
    sum_lines[f]++
    for (k = 1; k <= sum_n; k++) {
        eq = index(sum_kv[k], "=")
        if (!eq) continue
        key = substr(sum_kv[k], 1, eq - 1); val = substr(sum_kv[k], eq + 1); sub(/^\+/, "", val); val += 0
        if (key == "frame" || key == "through") continue
        if (key == "vblanks") { sum_vblanks[f] += val; continue }
        if (key == "frames") { sum_frames[f] += val; continue }
        if (!((f SUBSEP key) in sum_seen)) { sum_seen[f, key] = 1; sum_keys[f, ++sum_nkeys[f]] = key }
        sum_total[f, key] += val
    }
    next
}

/GPU clock check:/ { clock_check[f] = clock_check[f] "\n      " substr($0, index($0, "GPU clock check:")); if (/MORE THAN 1 %/) clock_bad[f] = 1 }
/scheduler thread CPU / || /^view: end:/ || /mh4n-switch: audio: stream queued/ || /mh4n-switch: audio: .*device late/ ||
/events of the sources, whole run/ || /^EXIT status=/ || /--audio-record: .*\.(wav|txt):/ { whole[f] = whole[f] "\n      " $0 }

# (0065) the sums of log i: each timer in ms per game frame (the total over the total frames of the lines), the biggest first, and
# the main counts per game frame. Nothing when the log has no `counters sum:` line in the window.
function print_sums(i,  k, n, key, nt, tk, tv, j, v, per, shown, other, nm, main) {
    if (!(i in sum_lines)) return
    printf "   renderer counters (MH4N_GPU_COUNTERS sums, 0065): %d lines, %d VBlanks, %d game frames\n", sum_lines[i], sum_vblanks[i], sum_frames[i]
    if (sum_frames[i] <= 0) { print "      no game frames in these lines: no value per game frame"; return }
    nt = 0
    for (k = 1; k <= sum_nkeys[i]; k++) {
        key = sum_keys[i, k]
        if (key ~ /_us$/) { nt++; tk[nt] = key; tv[nt] = sum_total[i, key] / 1000 / sum_frames[i] }
    }
    for (j = 2; j <= nt; j++) {
        v = tv[j]; key = tk[j]
        for (k = j - 1; k >= 1 && tv[k] < v; k--) { tv[k + 1] = tv[k]; tk[k + 1] = tk[k] }
        tv[k + 1] = v; tk[k + 1] = key
    }
    print "   timers, ms per game frame (the biggest first; they overlap: draw_us holds prep_us, vtx_us, tex_us, ...):"
    print "   (WALL time, not CPU: a section holds what blocks in it. Above the CPU of the renderer thread in this window, they hold waits)"
    if (!nt) print "      none in these lines"
    for (k = 1; k <= nt; k++) printf "      %-20s %8.2f\n", tk[k], tv[k]
    nm = split("native_draws cpu_path_draws pica_steps pica_decodes texture_uploads texture_binds submits vk_render_passes pass_begins writebacks pipeline_sync_builds pipeline_skipped fallback_draws tile_draws pingpongs cpu_vertices", main, " ")
    print "   main counts, per game frame:"
    shown = 0
    for (k = 1; k <= nm; k++) if ((i SUBSEP main[k]) in sum_seen) { printf "      %-20s %8.2f\n", main[k], sum_total[i, main[k]] / sum_frames[i]; shown++ }
    if (!shown) print "      none of the usual ones in these lines"
    other = ""
    for (k = 1; k <= sum_nkeys[i]; k++) {
        key = sum_keys[i, k]
        if (key ~ /_us$/) continue
        for (j = 1; j <= nm; j++) if (main[j] == key) break
        if (j > nm) other = other (other == "" ? "" : " ") key
    }
    if (other != "") printf "   other counts in these lines (not shown; their totals are in the log): %s\n", other
}

END {
    for (i = 1; i <= f; i++) {
        if (i in thread_line) option[i, "render-thread"] = "on"
        if (i in zero_copy_line) option[i, "zero-copy"] = zero_copy_line[i]
        if (i in bottom_line) option[i, "bottom-1x"] = bottom_line[i]
        option[i, "env"] = (i in env_line) ? env_line[i] : "none"
    }
    for (i = 1; i <= f; i++) {
        printf "== %s\n", name[i]
        printf "   options: shots=%s, screens-zero-copy=%s, render-thread=%s, scale=%s, audio target=%s%s%s\n", option_of(i, "shots"),
            option_of(i, "zero-copy"), option_of(i, "render-thread"), option_of(i, "scale"), option_of(i, "audio-target"), (option_of(i, "bottom-1x") == "on" ? ", bottom-1x=on" : ""),
            (option_of(i, "shots") == "?" ? " (no args: line in this log)" : "")
        if (option_of(i, "shots") == "yes") print "   WARNING: this run took screenshots: they disturb its timing and its audio (E104)"
        if (i in env_line) printf "   env (--env, not in the args: line): %s\n", env_line[i]
        if (!(i in lines)) { printf "   no view: line from game frame %d on: nothing in the window\n", from; print_sums(i); continue }
        seconds = t_last[i] - t_first[i]
        printf "   window: game frames %d to %d, %d s, %d lines\n", frame_first[i], frame_last[i], seconds, lines[i]
        n = sorted(i, "fps")
        rate = seconds > 0 ? sprintf("%.1f", (frame_last[i] - frame_first[i]) / seconds) : "n/a (one line)"
        printf "   game: %s frames/s (frames over time); of each second p5 %.1f, p50 %.1f, p95 %.1f\n", rate, p5(n), p50(n), p95(n)

        n = sorted(i, "gpu")
        if (!n) print "   GPU: not in these lines"
        else if (!(i in with_period)) {
            printf "   GPU: RAW p50 %.1f ms, p95 %.1f ms a frame (no gpu_ns_per_tick: NVK counted as 1 ns a tick); x 1.6276: p50 %.1f ms, p95 %.1f ms\n",
                p50(n), p95(n), p50(n) * 1.6276, p95(n) * 1.6276
        } else if (with_period[i] != lines[i] || (i in mixed)) {
            printf "   GPU: p50 %.1f ms, p95 %.1f ms, but the lines of this log do NOT all have one period: the unit is not known\n", p50(n), p95(n)
        } else if (!((i SUBSEP "p") in used)) {
            printf "   GPU: p50 %.1f ms, p95 %.1f ms, but gpu_ns_per_tick is n/a: the unit is not known\n", p50(n), p95(n)
        } else {
            printf "   GPU: p50 %.1f ms, p95 %.1f ms a frame (already in the %.4f ns a tick the log says; not multiplied)\n", p50(n), p95(n), used[i, "p"]
        }
        if (i in clock_check) {
            printf "   GPU clock check:%s%s\n", clock_check[i], (i in clock_bad) ? "\n      WARNING: the period used is more than 1 % off the measured one: the GPU times above have the wrong unit" : ""
        }
        printf "   screen: %.1f presented/s, %.1f dropped/s\n", presented[i] / lines[i], dropped[i] / lines[i]
        n = sorted(i, "sched")
        if (n) printf "   CPU of the scheduler thread, ms a game frame: p50 %.1f, p95 %.1f", p50(n), p95(n)
        else printf "   CPU per second: not in these lines (the end line below is of the whole run)"
        n = sorted(i, "render")
        if (n) printf "; of the renderer thread: p50 %.1f, p95 %.1f\n", p50(n), p95(n)
        else print ""
        if ((i SUBSEP "gpu_min") in clock) printf "   clocks, MHz (least to most): CPU %s, GPU %s, memory %s\n", range(i, "cpu"), range(i, "gpu"), range(i, "mem")
        else print "   clocks: not in these lines"
        print_sums(i)

        if ((i in base_line) && (i in end_line) && end_frame[i] > base_frame[i]) {
            printf "   audio in the window (AUDIO lines of frames %d to %d): underruns %d, overflows %d, dropped frames %d\n", base_frame[i], end_frame[i],
                field(end_line[i], "underruns") - field(base_line[i], "underruns"), field(end_line[i], "overflows") - field(base_line[i], "overflows"),
                field(end_line[i], "dropped") - field(base_line[i], "dropped")
        } else print "   audio in the window: n/a (it needs an AUDIO line at or before its start and one after: --audio-print)"
        if (i in has_dsp) printf "   DSP sources in the window: ran dry %d, refilled a frame late %d, loops again %d, same buffer again %d (what they mean: mh4n/dsp_counters.h)\n",
            dsp[i, "dry"], dsp[i, "refill"], dsp[i, "loop"], dsp[i, "again"]
        printf "   WHOLE RUN (the boot and the loads too, not the window):%s\n", (i in whole) ? whole[i] : " no end lines in this log"
    }
    if (f > 1) print "NOTE: the logs do not say which NRO ran nor how warm the pipeline cache was: check both before comparing"
    n_keys = split("shots zero-copy render-thread scale bottom-1x audio-target env other", keys, " ")
    for (i = 1; i <= f; i++) for (j = i + 1; j <= f; j++) {
        differ = 0; which = ""
        for (k = 1; k <= n_keys; k++) if (option_of(i, keys[k]) != option_of(j, keys[k])) { differ++; which = which (which == "" ? "" : ", ") keys[k] }
        if (differ > 1) printf "WARNING: %s and %s differ in %d of these options (%s): their difference is not the effect of one of them\n", name[i], name[j], differ, which
        else printf "NOTE: %s and %s differ in %s\n", name[i], name[j], differ == 1 ? "only one of these options: " which : "none of these options (a repeat, if the NRO is the same)"
        if (((i in with_period) ? 1 : 0) != ((j in with_period) ? 1 : 0) && (i in lines) && (j in lines))
            printf "WARNING: %s and %s give the GPU in different units (RAW and corrected): compare only the corrected values\n", name[i], name[j]
    }
}
' "${logs[@]}"
