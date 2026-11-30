#!/usr/bin/env bash
# S7-05 (0063): tools/audio_align.cpp, where one recording departs from another of the same sound, built and run in the PC image.
# Nothing runs on the console.
#
#   tools/audio_align.sh self-test               # the synthetic cases: each planted event found, and no event too many
#   tools/audio_align.sh REF.wav TEST.wav        # for --audio-record: REF = PREFIX_game.wav, TEST = PREFIX_out.wav (paths inside
#                                                # this repository: the private ones are in artifacts/, and so is what is
#                                                # written about them)
set -euo pipefail
IMG_PC='opensauce04/azahar-build-environment@sha256:b62af13c7c6bf17bb530aa56ce67458f1cfba44379055865af0d12fbd060e2cd'
cd "$(dirname "$0")/.."
[ $# -gt 0 ] || { sed -n '2,8p' "$0"; exit 2; }
args=()
if [ "$1" = self-test ]; then
    args=(--self-test)
else
    [ $# -eq 2 ] || { sed -n '2,8p' "$0"; exit 2; }
    args=("/mh4g/$1" "/mh4g/$2")
fi
MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD":/mh4g:ro "$IMG_PC" bash -c '
    export PATH=/usr/lib/llvm-19/bin:$PATH
    clang++ -std=c++20 -O3 -Wall -Wextra -Werror /mh4g/tools/audio_align.cpp -o /tmp/audio_align && /tmp/audio_align "$@"' \
    audio_align "${args[@]}"
