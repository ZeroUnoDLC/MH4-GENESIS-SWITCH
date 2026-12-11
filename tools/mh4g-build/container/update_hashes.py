"""Prints `code_sha1=<decompressed .code> sci_sha1=<first 64 bytes of the exheader>` of an extracted update.
Uses upstream's own tools (the pinned MH4UltimateDC tree). Prints hashes only.
usage: update_hashes.py <upstream tools dir> <dump dir with exheader.bin and code.bin>"""
import hashlib
import os
import sys

tools, dump = (os.path.abspath(a) for a in sys.argv[1:3])
sys.path.insert(0, tools)
import codebin2elf  # noqa: E402
import exheader as exh  # noqa: E402

with open(os.path.join(dump, "exheader.bin"), "rb") as f:
    raw = f.read()
with open(os.path.join(dump, "code.bin"), "rb") as f:
    code = codebin2elf.load_code(exh.parse(raw), f.read())
print(f"code_sha1={hashlib.sha1(code).hexdigest()} sci_sha1={hashlib.sha1(raw[:exh.SCI_SIZE]).hexdigest()}")
