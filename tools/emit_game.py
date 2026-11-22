#!/usr/bin/env python3
"""Re-emit the game's C from an update already extracted by upstream's build_game.py.

MH4 Genesis S2-14. build_game.py extracts the director's update .cia into <out>/dump
(code.bin, exheader.bin), then recompiles and compiles in one go. To try a change to the
translator (runtime/dekopon/patches/0004-*), only the recompile step has to run again: this
script repeats it from the extracted dump with the tools tree given (upstream MH4UltimateDC
68251476, patched or not), including the move of config/'s USA v1.3.0 addresses to EUR v1.1.0.
Nothing from the game is in this file; the dump and the C it writes stay outside Git.

usage: emit_game.py <mh4u tools dir> <dump dir> <out dir>
"""
from __future__ import annotations

import os
import struct
import sys
import time


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    tools, dump, out = (os.path.abspath(a) for a in argv)
    sys.path.insert(0, tools)
    import build_game  # noqa: E402  (upstream's, from `tools`)
    import codebin2elf  # noqa: E402
    import exheader as exh  # noqa: E402
    import recompile  # noqa: E402
    from recomp.analysis import Image  # noqa: E402

    config = os.path.join(os.path.dirname(tools), "config")
    with open(os.path.join(dump, "exheader.bin"), "rb") as f:
        exheader_bytes = f.read()
    header = exh.parse(exheader_bytes)
    with open(os.path.join(dump, "code.bin"), "rb") as f:
        code = codebin2elf.load_code(header, f.read())
    version = build_game.check_version(header, code)
    if not version or not build_game.buildable(version):
        print("not a version upstream's tables cover (USA v1.3.0 or EUR v1.1.0)", file=sys.stderr)
        return 1
    print(f"version: {version['name']}")
    program_id = struct.unpack_from("<Q", exheader_bytes, 0x200)[0]
    entries, hooks, tunables = build_game.translate_tables(
        version,
        recompile.load_entries(os.path.join(config, "functions.tsv"), [os.path.join(config, "extra_entries.txt")]),
        recompile.load_hooks(os.path.join(config, "hooks.txt")),
        recompile.load_tunables(os.path.join(config, "tunables.txt")))
    img = Image(code, header.text.address, recompile.code_size(header, code))
    segs = [(header.ro.address, header.ro.size), (header.data.address, header.data.size)]
    t0 = time.time()
    res = recompile.recompile(img, entries, out, data_segments=segs, title_id=program_id,
                              hooks=hooks, tunables=tunables, log=lambda m: print(m, flush=True))
    print(f"{res['report']['functions']} functions, {res['report']['hook_points']} hook points "
          f"in {time.time() - t0:.0f}s")
    for p in res["problems"]:
        print(f"  warning: {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
