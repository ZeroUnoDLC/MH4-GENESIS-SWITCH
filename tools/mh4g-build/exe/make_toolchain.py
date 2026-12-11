"""S7-09d part C: a trimmed copy of the Windows devkitA64 r30 install (GCC 16.1.0, binutils 2.46.0, newlib, libnx 4.12.0,
switch-tools) with only what the player's build runs: the C compiler (not C++, ObjC or LTO), the linker driver g++, binutils,
the runtime libraries, libnx and nacptool/elf2nro. Copy only: nothing is installed or changed on the source.
usage: python make_toolchain.py <devkitPro root, e.g. C:/devkitPro> <out dir>"""
import os
import shutil
import sys

src, out = sys.argv[1], sys.argv[2]
P = "aarch64-none-elf"
GCC = "16.1.0"
KEEP = [
    # drivers and binutils
    *(f"devkitA64/bin/{P}-{t}.exe" for t in ("gcc", "g++", "ar", "as", "ld", "ld.bfd", "strip", "objcopy", "nm", "ranlib")),
    f"devkitA64/libexec/gcc/{P}/{GCC}/cc1.exe", f"devkitA64/libexec/gcc/{P}/{GCC}/collect2.exe",
    f"devkitA64/libexec/gcc/{P}/{GCC}/lto-wrapper.exe", f"devkitA64/libexec/gcc/{P}/{GCC}/liblto_plugin.dll",
    # the runtime libraries, the startup files and the C headers
    f"devkitA64/lib/gcc/{P}/{GCC}",
    f"devkitA64/{P}/lib", f"devkitA64/{P}/bin", f"devkitA64/{P}/include",
    # libnx and the NRO tools
    "libnx/lib/libnx.a", "libnx/include", "libnx/switch.specs", "libnx/switch.ld", "libnx/default_icon.jpg",
    "tools/bin/nacptool.exe", "tools/bin/elf2nro.exe",
    "licenses",
]
SKIP_PARTS = {os.path.join(P, "include", "c++")}


def copy(rel):
    s, d = os.path.join(src, rel), os.path.join(out, rel)
    if not os.path.exists(s):
        print("missing:", rel)
        return 1
    if os.path.isdir(s):
        for dp, dirs, files in os.walk(s):
            r = os.path.relpath(dp, src)
            if any(r.replace("/", os.sep).endswith(x) or (x + os.sep) in (r + os.sep) for x in SKIP_PARTS):
                dirs[:] = []
                continue
            os.makedirs(os.path.join(out, r), exist_ok=True)
            for f in files:
                shutil.copyfile(os.path.join(dp, f), os.path.join(out, r, f))
    else:
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copyfile(s, d)
    return 0


shutil.rmtree(out, ignore_errors=True)
miss = sum(copy(k) for k in KEEP)
total = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs)
print(f"trimmed toolchain: {total / 1048576:.0f} MB, {miss} missing entries")
