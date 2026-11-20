"""Genera y prueba dos funciones propias con el emisor de MH4UltimateDC v0.1.7."""

import argparse
import contextlib
from pathlib import Path
import os
import struct
import subprocess
import sys
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path, help="checkout de MH4UltimateDC v0.1.7")
    parser.add_argument("--cc", default="cc", help="GCC, Clang o ejecutable zig")
    parser.add_argument("--emit-only", action="store_true", help="comprueba solo la traducción")
    parser.add_argument("--out", type=Path,
                        help="conserva el C emitido en esta carpeta; es la entrada MH4G_RECOMP_OUT de CMake")
    args = parser.parse_args()
    tools = args.upstream.resolve() / "tools"
    if not (tools / "recompile.py").is_file():
        parser.error(f"no se encuentra {tools / 'recompile.py'}")
    sys.path.insert(0, str(tools))
    from recompile import Image, recompile

    # ARM ADD r0,r0,#7; BX LR. Thumb ADDS r0,#3; BX LR.
    base = 0x100000
    code = struct.pack("<IIHH", 0xE2800007, 0xE12FFF1E, 0x3003, 0x4770)
    entries = {base: "arm", base + 8: "thumb"}
    build = Path(__file__).resolve().parents[1] / "build" / "recomp"
    build.mkdir(parents=True, exist_ok=True)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        workdir = contextlib.nullcontext(str(args.out.resolve()))
    else:
        workdir = tempfile.TemporaryDirectory(dir=build)
    with workdir as tmp:
        root = Path(tmp)
        result = recompile(Image(code, base, len(code)), entries, tmp)
        if result["problems"] or result["report"]["trap_instructions"]:
            raise RuntimeError(result["report"])
        if args.emit_only:
            where = f" en {root / 'src'}" if args.out else ""
            print(f"Emisión ARM y Thumb completada sin instrucciones trampa{where}.")
            return
        runtime = tools / "recomp" / "runtime"
        compiler = [args.cc]
        if Path(args.cc).stem.lower() == "zig":
            compiler.append("cc")
        exe = root / ("recomp_probe.exe" if os.name == "nt" else "recomp_probe")
        subprocess.run([*compiler, "-std=gnu11", "-O1", "-fno-strict-aliasing", "-fwrapv",
                        "-ffp-contract=off", "-frounding-math", "-DRC_PAGED", "-I", str(runtime),
                        *sorted((root / "src").glob("*.c")), runtime / "rc_dll.c",
                        Path(__file__).with_name("recomp_probe.c"), "-lm", "-o", exe], check=True)
        subprocess.run([exe], check=True)


if __name__ == "__main__":
    main()
