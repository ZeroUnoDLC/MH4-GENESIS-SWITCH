#!/usr/bin/env bash
# S7-05 (0063): tools/audio_repeats.cpp, the detector of repeated or cut sound in WAV files, built and run in the PC image.
# It reports CANDIDATES, never causes (its header says what each class is and cannot tell). Nothing runs on the console.
#
#   tools/audio_repeats.sh self-test            # the synthetic signals: recall and false positives
#   tools/audio_repeats.sh FILE.wav [FILE...]   # the candidates of these files (paths inside this repository: the private ones
#                                               # are in artifacts/, and so is what is written about them)
set -euo pipefail
IMG_PC='opensauce04/azahar-build-environment@sha256:b62af13c7c6bf17bb530aa56ce67458f1cfba44379055865af0d12fbd060e2cd'
cd "$(dirname "$0")/.."
[ $# -gt 0 ] || { sed -n '2,8p' "$0"; exit 2; }
args=()
if [ "$1" = self-test ]; then
    args=(--self-test)
else
    for f in "$@"; do args+=("/mh4g/$f"); done
fi
MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD":/mh4g:ro "$IMG_PC" bash -c '
    export PATH=/usr/lib/llvm-19/bin:$PATH
    clang++ -std=c++20 -O3 -Wall -Wextra -Werror -pthread /mh4g/tools/audio_repeats.cpp -o /tmp/audio_repeats && /tmp/audio_repeats "$@"' \
    audio_repeats "${args[@]}"
