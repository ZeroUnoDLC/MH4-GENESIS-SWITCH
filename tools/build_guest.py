"""Builds a freestanding guest test program into a 3DS ELF and recompiles it.

Same steps and toolchain as upstream's port/tests/build_svc_test.py (clang for armv6k with its
CFLAGS, upstream's runtime difftest_rt.c and its linker script, then tools/recompile.py), for a
program that lives outside upstream's tree. The program includes upstream's port/tests/svc.h.

usage: python3 tools/build_guest.py <MH4UltimateDC checkout> <program.c> <out dir>
Writes <out>/<program>.elf and the emitted C in <out>/src/. Needs clang, ld.lld, llvm-objcopy and
llvm-readelf on PATH. No game code.
"""
import argparse
import subprocess
import sys
from pathlib import Path


def build(upstream: Path, source: Path, out: Path) -> Path:
    sys.path.insert(0, str(upstream / "tools"))
    sys.path.insert(0, str(upstream / "port" / "tests"))
    import build_svc_test as bst  # noqa: E402  (BASE, LINKER_SCRIPT)
    import difftest as dt  # noqa: E402  (CFLAGS, RT_SOURCE)
    import recompile  # noqa: E402
    from recomp.analysis import Image  # noqa: E402

    out.mkdir(parents=True, exist_ok=True)
    program = source.stem
    objs = []
    for src in (source, Path(dt.RT_SOURCE)):
        obj = out / (src.name + ".o")
        subprocess.run(["clang", *dt.CFLAGS, f"-I{upstream / 'port' / 'tests'}", "-c", str(src),
                        "-o", str(obj)], check=True)
        objs.append(str(obj))
    script = out / f"{program}.ld"
    script.write_text(bst.LINKER_SCRIPT)
    elf = out / f"{program}.elf"
    subprocess.run(["ld.lld", "-T", str(script), *objs, "-o", str(elf)], check=True)
    image = out / f"{program}.bin"
    subprocess.run(["llvm-objcopy", "-O", "binary", str(elf), str(image)], check=True)

    entries, text_end = {}, bst.BASE
    listing = subprocess.run(["llvm-readelf", "-sS", str(elf)], capture_output=True, text=True,
                             check=True).stdout
    for line in listing.splitlines():
        parts = line.split()
        if len(parts) >= 8 and parts[3] == "FUNC":
            address = int(parts[1], 16)
            entries[address & ~1] = "thumb" if address & 1 else "arm"
        if "] .text" in line:
            i = parts.index(".text")
            text_end = int(parts[i + 2], 16) + int(parts[i + 4], 16)
    code = image.read_bytes()
    result = recompile.recompile(Image(code, bst.BASE, text_end - bst.BASE), entries, str(out),
                                 log=lambda *a: None)
    if result["problems"] or result["report"]["trap_instructions"]:
        raise SystemExit(f"recompilation problems: {result['problems']} {result['report']}")
    return elf


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("upstream", type=Path, help="MH4UltimateDC checkout (68251476)")
    parser.add_argument("source", type=Path, help="guest program, e.g. tests/guest/page_test.c")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    print(build(args.upstream.resolve(), args.source.resolve(), args.out.resolve()))


if __name__ == "__main__":
    main()
