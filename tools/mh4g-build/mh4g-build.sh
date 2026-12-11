#!/usr/bin/env bash
# MH4 Genesis: the player's build tool (Linux, macOS, Git Bash). Needs only Docker.
#   ./mh4g-build.sh --base <base game .3ds/.cci/.cxi> --update <update .cia> [--out <folder>] [options]
# Builds, on this machine, from YOUR OWN decrypted copy of Monster Hunter 4 Ultimate EUR v1.1.0, the folder out/sd/ to copy
# to the root of the Switch's SD card. Nothing of the game is distributed or leaves this machine. See README.md here.
#   --allow-unknown-romfs   continue when a RomFS hash is not the known one (UNTESTED)
#   --jobs N                compiler jobs (default: by the CPUs and the memory Docker sees)
#   --rebuild-image         build the Docker image again
#   --clean                 delete the tool's Docker volumes (mh4g-build-*) and the image, after showing them
#
#   ./mh4g-build.sh hdpack --pack <folder of an Azahar/Citra texture pack> [--out <folder>] [--name <name>] [--exclude-dir <folder name>]...
#   Converts your own texture pack, once, on this PC, into the single .hdpk archive the console reads (BC7 with mips; half
#   scale, 2048 longest side). It writes <out>/sd/switch/mh4g/native/hdpack/<name>.hdpk. The pack is read-only. See README.md.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
repo=$(cd "$here/../.." && pwd)
IMAGE=mh4g-build:s7-09d
VOLUMES="mh4g-build-work mh4g-build-nxvk mh4g-build-src mh4g-build-gen mh4g-build-code"
cmd=build; if [ "${1:-}" = hdpack ]; then cmd=hdpack; shift; fi
base="" update="" out="$PWD/out" allow=0 jobs="" rebuild=0 clean=0 pack="" packname="" excludes=()

usage() { sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; }
die() { echo "error: $1" >&2; echo "error (es): ${2:-$1}" >&2; exit 2; }
while [ $# -gt 0 ]; do
    case "$1" in
        --base) base=${2:?}; shift 2 ;;
        --update) update=${2:?}; shift 2 ;;
        --out) out=${2:?}; shift 2 ;;
        --jobs) jobs=${2:?}; shift 2 ;;
        --pack) pack=${2:?}; shift 2 ;;
        --name) packname=${2:?}; shift 2 ;;
        --exclude-dir) excludes+=("${2:?}"); shift 2 ;;
        --allow-unknown-romfs) allow=1; shift ;;
        --rebuild-image) rebuild=1; shift ;;
        --clean) clean=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) usage; die "unknown option $1" "opción desconocida $1" ;;
    esac
done

command -v docker >/dev/null || die "Docker is not installed or not on the PATH." "Docker no está instalado."
docker info >/dev/null 2>&1 || die "Docker is not running: start Docker Desktop (or the Docker service) and try again." "Docker no está en marcha."

if [ "$clean" = 1 ]; then
    echo "This deletes the Docker volumes and image of this tool (the generated C, the build caches, the image):"
    for v in $VOLUMES; do echo "  volume $v"; done; echo "  image  $IMAGE"
    printf 'Delete them? [y/N] '; read -r a
    [ "$a" = y ] || [ "$a" = Y ] || { echo "nothing deleted"; exit 0; }
    for v in $VOLUMES; do docker volume rm "$v" 2>/dev/null || true; done
    docker image rm "$IMAGE" 2>/dev/null || true
    exit 0
fi

if [ "$cmd" = hdpack ]; then
    [ -n "$pack" ] || { usage; die "give --pack." "falta --pack."; }
    [ -d "$pack" ] || die "the texture pack must be a folder that exists: $pack" "el paquete tiene que ser una carpeta que exista: $pack"
else
    [ -n "$base" ] && [ -n "$update" ] || { usage; die "give --base and --update." "faltan --base y --update."; }
    [ -e "$base" ] || die "the base file does not exist: $base" "no existe el archivo base: $base"
    [ -e "$update" ] || die "the update file does not exist: $update" "no existe la actualización: $update"
fi
case "$out" in /*|[A-Za-z]:*) ;; *) out="$PWD/$out" ;; esac
abs() { (cd "$(dirname "$1")" && printf '%s/%s' "$(pwd)" "$(basename "$1")"); }
if [ "$cmd" = hdpack ]; then pack=$(cd "$pack" && pwd); else base=$(abs "$base"); update=$(abs "$update"); fi
out=$(cd "$(dirname "$out")" 2>/dev/null && printf '%s/%s' "$(pwd)" "$(basename "$out")" || printf '%s' "$out")

# the output must not be inside this checkout: nothing made from the game may land in Git
case "$out/" in "$repo"/*) die "the output folder $out is inside the repository checkout $repo: choose a folder outside it." \
    "la carpeta de salida $out está dentro del repositorio: elige una fuera de él." ;; esac

mkdir -p "$out"
# paths as Docker wants them (Git Bash on Windows gives /c/...)
dpath() { if command -v cygpath >/dev/null 2>&1; then cygpath -m "$1"; else printf '%s' "$1"; fi; }
export MSYS_NO_PATHCONV=1

if [ "$rebuild" = 1 ] || ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
    echo "== building the Docker image $IMAGE (first time: ~10 GB of downloads, several minutes)"
    docker build -t "$IMAGE" -f "$(dpath "$here/Dockerfile")" "$(dpath "$here/container")"
fi
for v in $VOLUMES; do docker volume create "$v" >/dev/null; done

run() { docker run --rm "$@"; }
stage_t0=$SECONDS
stage_done() { echo "-- stage time: $((SECONDS - stage_t0)) s"; stage_t0=$SECONDS; }
common=(-v "$(dpath "$repo/tools"):/tools:ro" -v "$(dpath "$repo/runtime"):/runtime:ro")
if [ "$cmd" = hdpack ]; then
    echo "== the runtime tree (needs the network the first time)"
    run "${common[@]}" -v mh4g-build-src:/src "$IMAGE" bash /tools/mh4g-build/container/pipeline.sh fetch-tree
    exfile=""; for e in "${excludes[@]+"${excludes[@]}"}"; do exfile+="$e"$'\n'; done
    echo "== the texture pack"
    run "${common[@]}" -v mh4g-build-work:/work -v mh4g-build-src:/src -v "$(dpath "$pack"):/in/pack:ro" -v "$(dpath "$out"):/out" \
        -e HOST_OUT="$(dpath "$out")" -e HOST_REPO="$(dpath "$repo")" -e EXCLUDE_DIRS="$exfile" ${packname:+-e PACK_NAME="$packname"} ${jobs:+-e JOBS="$jobs"} \
        "$IMAGE" bash /tools/mh4g-build/container/pipeline.sh hdpack
    stage_done
    echo "Done. Copy the CONTENT of $out/sd to the root of the SD card."
    exit 0
fi
echo "== sources (needs the network the first time)"
run "${common[@]}" -v mh4g-build-nxvk:/work -v mh4g-build-src:/src "$IMAGE" bash /tools/mh4g-build/container/pipeline.sh fetch
stage_done
echo "== NXVK, the Vulkan driver (first time: several minutes)"
run "${common[@]}" -v mh4g-build-nxvk:/work "$IMAGE" bash /tools/mh4g-build/container/pipeline.sh nxvk
stage_done
echo "== the build"
run "${common[@]}" \
    -v mh4g-build-work:/work -v mh4g-build-src:/src -v mh4g-build-nxvk:/nxvk:ro -v mh4g-build-gen:/g04 -v mh4g-build-code:/code \
    -v "$(dpath "$(dirname "$base")"):/in/base-dir:ro" -v "$(dpath "$(dirname "$update")"):/in/update-dir:ro" \
    -v "$(dpath "$out"):/out" \
    -e BASE_NAME="$(basename "$base")" -e UPDATE_NAME="$(basename "$update")" -e ALLOW_UNKNOWN_ROMFS="$allow" \
    -e HOST_OUT="$(dpath "$out")" -e HOST_REPO="$(dpath "$repo")" ${jobs:+-e JOBS="$jobs"} \
    "$IMAGE" bash /tools/mh4g-build/container/pipeline.sh main
stage_done
echo "Done. Copy the CONTENT of $out/sd to the root of the SD card."
