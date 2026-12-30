"""S7-09d part C: the patched Python generators that travel in the .exe, built from the pinned checkouts of the tool's volumes:
  mh4u   MH4UltimateDC 68251476 + runtime/dekopon/patches/0004   (translator: recompile.py, recomp/*, emit_game.py)
  native MH4UltimateDC-native 4115c4e                             (prepare_game.py)
  mh4n   4u-native cd1b36ed mh4n/ + patches-mh4n 0001-0176       (pica_native.py and the runtime headers the C is compiled against)
Run in the tool's image:
  docker run --rm -v mh4g-build-src:/src:ro -v mh4g-build-work:/work:ro -v <repo>/tools:/tools:ro -v <out>:/out mh4g-build:s7-09d \
      python3 /tools/mh4g-build/exe/make_snapshot.py
Only Python sources and the small config tables (no game data, no tests, no Ghidra or Android files). Writes /out/snapshot and a
manifest with the SHA-256 of every file."""
import hashlib
import os
import shutil
import sys

OUT = "/out/snapshot"
SKIP_DIRS = {"__pycache__", ".git", "tests", "ghidra", "android", "golden", "dsp_oracle", "layeredfs_oracle", "layout_oracle"}
SKIP_FILES = {"mt_classes.tsv"}    # 993 class names read from the game's binary: public upstream, and only its disassembler uses them


def copy_tree(src, dst):
    for d, dirs, files in os.walk(src):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        rel = os.path.relpath(d, src)
        os.makedirs(os.path.join(dst, rel), exist_ok=True)
        for f in files:
            if f in SKIP_FILES or f.endswith((".pyc", ".so", ".dll")):
                continue
            shutil.copyfile(os.path.join(d, f), os.path.join(dst, rel, f))


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    for name, root, parts in (("mh4u", "/src/mh4u", ("tools", "config")), ("native", "/src/native", ("tools", "config")),
                              ("mh4n", "/work/mh4n-src", ("tools",))):
        for p in parts:
            copy_tree(os.path.join(root, p), os.path.join(OUT, name, p))
    # the generator driver the project owns (tools/emit_game.py of the repository)
    shutil.copyfile("/tools/emit_game.py", os.path.join(OUT, "emit_game.py"))
    # the runtime headers the generated C is compiled against must be those of the patched mh4n tree (RC_TICKF, flat entry, ...)
    for f in ("recomp.h", "rc_dll.c", "pica_native.h"):
        assert os.path.isfile(os.path.join(OUT, "mh4n", "tools", "recomp", "runtime", f)), f
    lines = []
    for d, _, files in os.walk(OUT):
        for f in files:
            p = os.path.join(d, f)
            lines.append((os.path.relpath(p, OUT).replace(os.sep, "/"), hashlib.sha256(open(p, "rb").read()).hexdigest()))
    with open(os.path.join(OUT, "MANIFEST.sha256"), "w", newline="\n") as f:
        for n, h in sorted(lines):
            f.write(f"{h}  {n}\n")
    print(f"snapshot: {len(lines)} files, {sum(os.path.getsize(os.path.join(OUT, n)) for n, _ in lines) / 1048576:.1f} MB")


if __name__ == "__main__":
    main()
