#!/usr/bin/env bash
# S7-09d part B, the gate: the runtime built with NO game input (a one-function stub in place of libcode.a, no PICA table) must give
# the same objects as the real build, and archives with the same members. Own volume only:
#   docker run --rm -v mh4g-build-work:/work -v mh4g-build-nxvk:/nxvk:ro -v <repo>/tools:/tools:ro mh4g-build:s7-09d bash /tools/mh4g-build/exe/probe_nogame.sh
# The real build directory (build-mh4n-nro-view) is moved to bk-view first and put back at the end.
set -euo pipefail
D=/opt/devkitpro/devkitA64/bin/aarch64-none-elf
cd /work
[ -d bk-view ] || mv build-mh4n-nro-view bk-view
rm -rf stub build-mh4n-nro-view; mkdir stub
printf 'void mh4g_stub(void) {}\n' > stub/s.c; $D-gcc -c stub/s.c -o stub/s.o; $D-ar rc stub/libstub.a stub/s.o
export BASE=mh4n GIT_DIR=/nonexistent
cmake -S /work/mh4n-src/native -B /work/build-mh4n-nro-view -G Ninja -DCMAKE_TOOLCHAIN_FILE=/opt/devkitpro/cmake/Switch.cmake \
  -DCMAKE_BUILD_TYPE=Release -DMH4N_APP=OFF -DMH4N_TESTS=OFF -DMH4N_WERROR=OFF -DMH4N_STATIC_CODE_LIBRARY=/work/stub/libstub.a \
  -DMH4N_PREEMPT_DIRECT=ON -DMH4N_NXVK_ROOT=/nxvk -UCMAKE_EXE_LINKER_FLAGS > /work/probe-cmake.log 2>&1
ninja -C /work/build-mh4n-nro-view -k 0 -j "$(nproc)" mh4u_native_runner_nx > /work/probe-build.log 2>&1 || true   # the link fails: no game code
(cd bk-view; find . -name '*.o' | sort > /tmp/oa; xargs -a /tmp/oa sha256sum | sort -k2 > /tmp/ha)
(cd build-mh4n-nro-view; find . -name '*.o' | sort > /tmp/ob; xargs -a /tmp/ob sha256sum | sort -k2 > /tmp/hb)
echo "objects: real $(wc -l < /tmp/oa), no game $(wc -l < /tmp/ob); differing lines: $(diff /tmp/ha /tmp/hb | grep -c '^[<>]')"
n=0; bad=0
for a in bk-view/lib/*.a; do
    l=$(basename "$a"); n=$((n+1)); mkdir -p /tmp/x /tmp/y; find /tmp/x /tmp/y -name '*.o' -delete
    (cd /tmp/x && $D-ar x "/work/$a"); (cd /tmp/y && $D-ar x "/work/build-mh4n-nro-view/lib/$l")
    diff -q <(cd /tmp/x; sha256sum *.o | sort -k2) <(cd /tmp/y; sha256sum *.o | sort -k2) > /dev/null || { bad=$((bad+1)); echo "MEMBERS DIFFER $l"; }
done
echo "archives compared: $n, with different members: $bad"
rm -rf build-mh4n-nro-view stub; mv bk-view build-mh4n-nro-view
[ "$bad" = 0 ] && [ "$(diff /tmp/ha /tmp/hb | grep -c '^[<>]')" = 0 ]
