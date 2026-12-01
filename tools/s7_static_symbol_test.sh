#!/usr/bin/env bash
# S7-05 (0066): the test of what CodeLibrary hands out when the code is LINKED IN (MH4N_STATIC_CODE, the console's NRO): a symbol of
# the linked code other than the two it always had (rc_code_init, rc_build_mode) must come out of Symbol(), or the renderer's
# host_.CodeSymbol("pica_native_table") finds nothing and every PICA program stays interpreted (E110: no "compiled" line).
# It compiles native/src/cpu/code_library.cpp of the patched tree (or the file named by LIB_CPP) with -DMH4N_STATIC_CODE against
# stand-ins for the linked code, in the PC image, and runs two programs:
#   with   a code that has a table symbol (pica_native_table, a synthetic one): Symbol() must return exactly it, and the other
#          optional symbols stay null;
#   without a code that has none: Symbol() must return null (the linked code of the g1 and svc variants, which carry no table).
# Nothing of the game is in it. Needs the volume mh4g-s7 (the prepared tree). Exit status 0: both pass.
#   tools/s7_static_symbol_test.sh                 # the file of the prepared tree
#   LIB_CPP=/mh4g/path/code_library.cpp tools/s7_static_symbol_test.sh
set -euo pipefail

IMG_PC='opensauce04/azahar-build-environment@sha256:b62af13c7c6bf17bb530aa56ce67458f1cfba44379055865af0d12fbd060e2cd'
if [ -z "${INSIDE:-}" ]; then
    MSYS_NO_PATHCONV=1 docker run --rm -e INSIDE=1 -e LIB_CPP="${LIB_CPP:-}" -v mh4g-s7:/s7:ro -v "$PWD":/mh4g:ro "$IMG_PC" \
        bash /mh4g/tools/s7_static_symbol_test.sh
    exit $?
fi

T=/s7/mh4n-src
LIB=${LIB_CPP:-$T/native/src/cpu/code_library.cpp}
D=$(mktemp -d)
trap 'rm -rf "$D"' EXIT
export PATH=/usr/lib/llvm-19/bin:$PATH

cat > "$D/test.cpp" <<'EOF'
#include <cstdio>
#include <cstring>
#include "callbacks.h"
#include "mh4n/cpu.h"
#include "recomp_c.h"

// the linked code's two symbols, as rc_dll.c gives them (the real context-size check is not what this tests)
extern "C" {
extern const u32 rc_build_mode = 1;
int rc_code_init(const RHost*, RCodeInfo* info) {
    std::memset(info, 0, sizeof(*info));
    return 1;
}
#if defined(WITH_TABLE)
const void* pica_native_table(unsigned* count, unsigned* version) {
    *count = 0;
    *version = 1;
    return nullptr;
}
#endif
}

namespace mh4n {
void CodeHostCallbacks::Call(RCtx*, u32) {}
void CodeHostCallbacks::Svc(RCtx*, u32, u32) {}
void CodeHostCallbacks::Trap(RCtx*, u32, u32) {}
void CodeHostCallbacks::BadReturn(RCtx*, u32, u32) {}
void CodeHostCallbacks::Budget(RCtx*) {}
u32 CodeHostCallbacks::SlowRead(RCtx*, u32, u32) { return 0; }
void CodeHostCallbacks::SlowWrite(RCtx*, u32, u32, u32) {}
}  // namespace mh4n

int main() {
    volatile u32 flag = 0;
    std::string error;
    auto lib = mh4n::CodeLibrary::Load("static", false, &flag, &error);
    if (!lib) {
        std::printf("FAIL: Load: %s\n", error.c_str());
        return 2;
    }
    void* got = lib->Symbol("pica_native_table");
    int bad = 0;
#if defined(WITH_TABLE)
    if (got != reinterpret_cast<void*>(&pica_native_table)) {
        std::printf("FAIL: Symbol(\"pica_native_table\") = %p, expected the linked table %p\n", got,
                    reinterpret_cast<void*>(&pica_native_table));
        ++bad;
    }
#else
    if (got != nullptr) {
        std::printf("FAIL: Symbol(\"pica_native_table\") = %p with no table linked, expected null\n", got);
        ++bad;
    }
#endif
    if (lib->Symbol("no_such_symbol") != nullptr) {
        std::printf("FAIL: an unknown symbol is not null\n");
        ++bad;
    }
    if (lib->Symbol("rc_build_mode") == nullptr) {
        std::printf("FAIL: rc_build_mode (it always came out) is gone\n");
        ++bad;
    }
    std::printf("%s\n", bad == 0 ? "ok" : "FAILED");
    return bad == 0 ? 0 : 1;
}
EOF

inc=(-I"$T/native/include" -I"$T/native/src/cpu" -I"$T/native/third_party/fmt/include" -I"$T/tools/recomp/runtime" -I"$T/native/src")
rc=0
for v in with without; do
    def=(); [ "$v" = with ] && def=(-DWITH_TABLE)
    clang++ -std=c++20 -O0 -DMH4N_STATIC_CODE=1 -DFMT_HEADER_ONLY=1 "${def[@]}" "${inc[@]}" "$LIB" "$T/native/src/common/crc32.cpp" "$D/test.cpp" -o "$D/t-$v" 2> "$D/cc-$v.log" || {
        echo "$v: does not compile"; head -20 "$D/cc-$v.log"; rc=1; continue; }
    echo -n "$v a table: "
    "$D/t-$v" || rc=1
done
exit $rc
