#!/usr/bin/env bash
# MH4 Genesis, the player's build tool: the steps that run INSIDE the container (S7-09b).
# Called by mh4g-build.sh. Stages: fetch, nxvk, main. Prints only hashes and sizes of the player's files.
# Mounts: /tools and /runtime (this repository, read-only), /work /src /g04 /code (the tool's own volumes), /nxvk (ro),
# /in/base-dir and /in/update-dir (the player's files, read-only), /out (the output folder).
set -euo pipefail

# ---- the pins (docs/platform/herramienta-mh4g-build.md, section 3.2) ----
NXVK_SHA=a5841f80f80567a15a27653ded53a50d565d28c9;     NXVK_TREE=81a8d0bd4d3ddc9eb481d49d42192b79ded0558e
MH4U_SHA=68251476c441ef0c716967b8345f1b89988dc3c8;     MH4U_TREE=9b043a16e055007712cabea6bf4111bc667ac488
MH4U_PATCH_SHA256=d939f65fb1bb40c3c72aec1bfa699b893fd974c3e21361ee2436035fe7dbcb0f
NATIVE_SHA=4115c4ec4746ea5649bdff7ce0d68ec1a2ea933f;   NATIVE_TREE=d69deb202fb3688622e43335a2bf97c9a0f54888
U4N_SHA=cd1b36ed502c4a457497ee457ab64ebeae220bb4;      U4N_MH4N_TREE=d45a9b3d6dd447994294a0f05cd5208359f50cda
LIBNVK_SHA256_REFERENCE=684b8d8d   # the one our own build gave (a note, not a gate: the build may differ in bytes)

core() { python3 -I -c 'import sys; sys.path.insert(0, "/tools/mh4g-build"); from mh4g_build.cli import main; sys.exit(main(sys.argv[1:]))' "$@"; }
say() { printf '== [+%ss] %s\n' "$SECONDS" "$*"; }
refuse() { printf 'error: %s\nerror (es): %s\n' "$1" "${2:-$1}" >&2; exit 2; }

# fetch_commit <dir> <url> <sha> <rev-parse spec of the tree> <expected tree> [nocheckout]: a shallow copy of one commit, its tree checked
fetch_commit() {
    local dir=$1 url=$2 sha=$3 spec=$4 want=$5 nocheckout=${6:-}
    if [ ! -d "$dir/.git" ]; then mkdir -p "$dir"; git init -q "$dir"; fi
    if ! git -C "$dir" cat-file -e "$sha^{commit}" 2>/dev/null; then
        git -C "$dir" fetch -q --depth 1 "$url" "$sha"
    fi
    local got; got=$(git -C "$dir" rev-parse "$spec")
    [ "$got" = "$want" ] || { echo "error: $url at $sha has tree $got, expected $want: nothing was built" >&2; exit 1; }
    [ -n "$nocheckout" ] || git -C "$dir" -c advice.detachedHead=false checkout -q --force "$sha"
    echo "$url @ ${sha:0:8}: tree ${got:0:8} ok"
}

stage_fetch() {
    git config --global --add safe.directory '*'
    fetch_commit /work https://github.com/PalindromicBreadLoaf/nxvk.git "$NXVK_SHA" "$NXVK_SHA^{tree}" "$NXVK_TREE"
    fetch_commit /src/mh4u https://github.com/CompaLarios18/MH4UltimateDC.git "$MH4U_SHA" "$MH4U_SHA^{tree}" "$MH4U_TREE"
    local patch=/runtime/dekopon/patches/0004-recomp-nzcv-liveness.patch got
    got=$(sha256sum "$patch" | cut -d' ' -f1)
    [ "$got" = "$MH4U_PATCH_SHA256" ] || { echo "error: $patch has SHA-256 $got, expected $MH4U_PATCH_SHA256" >&2; exit 1; }
    git -C /src/mh4u apply --check "$patch" && git -C /src/mh4u apply "$patch"
    echo "patch 0004 applied to the translator"
    fetch_commit /src/native https://github.com/CompaLarios18/MH4UltimateDC.git "$NATIVE_SHA" "$NATIVE_SHA^{tree}" "$NATIVE_TREE"
    fetch_commit /src/4u https://github.com/khorne-hub/4u-native.git "$U4N_SHA" "$U4N_SHA:mh4n" "$U4N_MH4N_TREE" nocheckout
}

stage_nxvk() {
    cd /work
    # Mesa files use __DATE__/__TIME__; GCC takes SOURCE_DATE_EPOCH for them, so the NRO does not change with the build's clock
    git config --global --add safe.directory '*'
    export SOURCE_DATE_EPOCH; SOURCE_DATE_EPOCH=$(git -C /work log -1 --format=%ct)
    if [ -f switch/build/cross/src/nouveau/vulkan/libnvk.a ]; then
        echo "NXVK driver already built"
    else
        test -f switch/rust/aarch64-switch-horizon.json
        make driver CONTAINER= DEVKITPRO=/opt/devkitpro > /work/driver-build.log 2>&1 || { tail -30 /work/driver-build.log; exit 1; }
    fi
    echo "libnvk.a: $(stat -c %s switch/build/cross/src/nouveau/vulkan/libnvk.a) bytes, SHA-256 $(sha256sum switch/build/cross/src/nouveau/vulkan/libnvk.a | cut -d' ' -f1) (our reference starts $LIBNVK_SHA256_REFERENCE)"
}

prepare_tree() {
    if [ -d /work/mh4n-src/.git ]; then
        BASE=mh4n bash /tools/s6_native.sh prepare < /dev/null
    else
        git -C /src/4u archive --format=tar "$U4N_SHA" mh4n | BASE=mh4n bash /tools/s6_native.sh prepare
    fi
}

stage_fetch_tree() {
    git config --global --add safe.directory '*'
    fetch_commit /src/4u https://github.com/khorne-hub/4u-native.git "$U4N_SHA" "$U4N_SHA:mh4n" "$U4N_MH4N_TREE" nocheckout
}

# hdpack: the player's Azahar/Citra texture pack -> one .hdpk for the console (BC7 with mips), with mh4n_hdpack built from the
# same pinned runtime tree. The defaults are those of the project's own archive (E145): --scale half --max-size 2048 --verify.
stage_hdpack() {
    local name args=() line first=1 pack=/in/pack
    [ -n "${HOST_OUT:-}" ] && core check-out --out "$HOST_OUT" --repo "$HOST_REPO"
    core credits
    say "the texture pack"
    local exargs=(); local e
    if [ -n "${EXCLUDE_DIRS:-}" ]; then
        while IFS= read -r e; do [ -n "$e" ] && exargs+=(--exclude-dir "$e"); done <<< "$EXCLUDE_DIRS"
    fi
    while IFS= read -r line; do
        if [ $first = 1 ]; then name=${line#name=}; first=0; else args+=("$line"); fi
    done < <(core hdpack-check --pack "$pack" ${PACK_NAME:+--name "$PACK_NAME"} "${exargs[@]}")
    [ -n "${name:-}" ] || exit 2
    say "the tool mh4n_hdpack (runtime tree ${U4N_SHA:0:8} + patches-mh4n)"
    export BASE=mh4n
    prepare_tree
    local b=/work/build-hdpack jobs=${JOBS:-$(nproc)}
    GIT_DIR=/nonexistent cmake -S /work/mh4n-src/native -B "$b" -G Ninja -DCMAKE_BUILD_TYPE=Release -DMH4N_APP=OFF -DMH4N_TESTS=OFF \
        -DMH4N_WERROR=OFF > /work/hdpack-cmake.log 2>&1 || { tail -20 /work/hdpack-cmake.log; exit 1; }
    GIT_DIR=/nonexistent ninja -C "$b" -j "$jobs" mh4n_hdpack_tool > /work/hdpack-build.log 2>&1 || { tail -30 /work/hdpack-build.log; exit 1; }
    local out_dir=/out/sd/switch/mh4g/native/hdpack
    mkdir -p "$out_dir"
    say "converting (several minutes: every image is encoded to BC7)"
    "$b/bin/mh4n_hdpack" "$pack" -o "$out_dir/$name.hdpk" "${args[@]}"
    echo "archive: $out_dir/$name.hdpk ($(stat -c %s "$out_dir/$name.hdpk") bytes)"
    echo "Copy the content of the 'sd' folder to the root of the SD card (or only that .hdpk into switch/mh4g/native/hdpack/)."
}

stage_main() {
    local base=/in/base-dir/$BASE_NAME update=/in/update-dir/$UPDATE_NAME
    local game=/out/sd/switch/mh4g/native/game nro_dir=/out/sd/switch/mh4g-genesis
    core credits
    [ -n "${HOST_OUT:-}" ] && core check-out --out "$HOST_OUT" --repo "$HOST_REPO"
    local jobs
    jobs=${JOBS:-$(core jobs --cpus "$(nproc)" --mem-gb "$(awk '/MemTotal/ {printf "%.1f", $2/1048576}' /proc/meminfo)")}
    say "inputs (hashes and sizes only)"
    core check-input --role base --path "$base"
    core check-input --role update --path "$update"
    # integrity gate (no flag): the dumps' own hashes (NCCH + the RomFS hash tree)
    for f in "$base" "$update"; do
        if ! python3 -B /src/mh4u/tools/verify_ncch.py "$f" > /work/verify.log 2>&1; then
            tail -5 /work/verify.log
            refuse "the integrity check of a dump failed (damaged or incomplete copy): no build was made. There is no flag to skip it." \
                   "falló la comprobación de integridad de un volcado (copia dañada o incompleta): no se construyó nada."
        fi
        echo "integrity ok ($(stat -c %s "$f") bytes)"
    done
    say "version"
    rm -rf /work/dump && mkdir -p /work/dump
    python3 -B /src/mh4u/tools/extract_ncch.py "$update" -o /work/dump > /work/extract.log 2>&1 || { tail -5 /work/extract.log; refuse "the update could not be read (is it a decrypted .cia?)." "no se pudo leer la actualización (¿es un .cia descifrado?)."; }
    local hashes code_sha1 sci_sha1
    hashes=$(python3 -B /tools/mh4g-build/container/update_hashes.py /src/mh4u/tools /work/dump)
    echo "$hashes"
    code_sha1=${hashes#code_sha1=}; code_sha1=${code_sha1%% *}; sci_sha1=${hashes##*sci_sha1=}
    core check-version --code-sha1 "$code_sha1" --sci-sha1 "$sci_sha1"

    say "the game folder"
    rm -rf "$game"; mkdir -p "$game"
    python3 -B /src/native/tools/native/prepare_game.py --base "$base" --update "$update" -o "$game" 2>&1 \
        | sed -e "s#$base#<base>#g" -e "s#$update#<update>#g" | grep -v -e '^input ' -e '^base game' -e '^update ' || true
    [ -f "$game/romfs.bin" ] || refuse "the game folder was not made (see above)." "no se pudo armar la carpeta del juego."
    rm -f "$game/info.txt"
    local allow=(); [ "${ALLOW_UNKNOWN_ROMFS:-0}" = 1 ] && allow=(--allow-unknown-romfs)
    core check-romfs --name romfs.bin --path "$game/romfs.bin" "${allow[@]}"
    core check-romfs --name update_romfs.bin --path "$game/update_romfs.bin" "${allow[@]}"

    say "the game's C (the translator at ${MH4U_SHA:0:8} + patch 0004)"
    local stamp="$code_sha1 $MH4U_SHA $MH4U_PATCH_SHA256"
    if [ -f /g04/s1/stamp ] && [ "$(cat /g04/s1/stamp)" = "$stamp" ] && [ -d /g04/s1/new/src ]; then
        echo "the C is up to date ($(ls /g04/s1/new/src | wc -l) files)"
    else
        rm -rf /g04/s1/new /g04/s1/stamp; mkdir -p /g04/s1
        python3 -B /tools/emit_game.py /src/mh4u/tools /work/dump /g04/s1/new
        echo "$stamp" > /g04/s1/stamp
    fi

    say "the runtime tree (4u-native ${U4N_SHA:0:8} + patches-mh4n)"
    export BASE=mh4n JOBS=$jobs
    prepare_tree

    say "the game's code for the console ($jobs jobs)"
    PICA_ROMFS=$game/romfs.bin bash /tools/s6_native.sh code-switch g1rt

    say "the NRO"
    rm -rf /work/nro-out; mkdir -p /work/nro-out "$nro_dir"
    # GIT_DIR points nowhere so the build's `git describe` fails and the program says revision "unknown": the revision of a
    # tree made here would be a hash of a local commit (date, author), a different NRO on every run
    GIT_DIR=/nonexistent OUT=/work/nro-out bash /tools/s6_native.sh runner-nro view
    # the hbmenu icon: the game's own (its SMDH, 48x48 -> 256x256 JPEG), made here and never shipped; elf2nro puts it in the NRO
    if core make-icon --icon-bin "$game/icon.bin" --out /work/icon.jpg; then
        B=/work/build-mh4n-nro-view
        /opt/devkitpro/tools/bin/elf2nro "$B/bin/mh4u_native_runner_nx.elf" /work/nro-out/send/dekopon-game.nro \
            --icon=/work/icon.jpg --nacp="$B/runner/mh4u_native_runner.nacp"
    else
        echo "the generic icon stays"
    fi
    cp /work/nro-out/send/dekopon-game.nro "$nro_dir/mh4g-genesis.nro"
    mkdir -p /out/sd/switch/mh4g/native/user-play

    say "manifest"
    core manifest --root /out/sd --out /out/MANIFEST.txt
    echo "SD folder: /out/sd ($(du -sh /out/sd | cut -f1))"
    core final-notice --nro "out/sd/switch/mh4g-genesis/mh4g-genesis.nro"
}

case "${1:-}" in
    fetch) stage_fetch ;;
    nxvk) stage_nxvk ;;
    main) stage_main ;;
    fetch-tree) stage_fetch_tree ;;
    hdpack) stage_hdpack ;;
    *) echo "usage: pipeline.sh fetch|nxvk|main|fetch-tree|hdpack" >&2; exit 2 ;;
esac
