import argparse
import hashlib
import os
import sys

from . import formats, hdpack, icon, layout, messages, resources, romfs, versions
from .errors import Refusal


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 22)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def _walk(root):
    for d, _, files in os.walk(root):
        for n in files:
            full = os.path.join(d, n)
            yield os.path.relpath(full, root).replace(os.sep, "/"), full


def _parser():
    ap = argparse.ArgumentParser(prog="mh4g_build")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("check-out"); p.add_argument("--out", required=True); p.add_argument("--repo", required=True)
    p = sub.add_parser("check-version"); p.add_argument("--code-sha1", required=True); p.add_argument("--sci-sha1", required=True)
    p = sub.add_parser("check-input"); p.add_argument("--role", choices=("base", "update"), required=True); p.add_argument("--path", required=True)
    p = sub.add_parser("check-romfs"); p.add_argument("--name", required=True); p.add_argument("--path", required=True)
    p.add_argument("--allow-unknown-romfs", action="store_true")
    p = sub.add_parser("manifest"); p.add_argument("--root", required=True); p.add_argument("--out", required=True)
    p = sub.add_parser("jobs"); p.add_argument("--cpus", type=int, required=True); p.add_argument("--mem-gb", type=float, required=True)
    p = sub.add_parser("hdpack-check"); p.add_argument("--pack", required=True); p.add_argument("--name")
    p.add_argument("--exclude-dir", action="append", default=[])
    p = sub.add_parser("make-icon"); p.add_argument("--icon-bin", required=True); p.add_argument("--out", required=True)
    sub.add_parser("credits")
    p = sub.add_parser("final-notice"); p.add_argument("--nro", required=True)
    return ap


def main(argv):
    try:
        args = _parser().parse_args(argv)
    except SystemExit:
        return 2
    try:
        if args.cmd == "check-out":
            layout.check_out(args.out, args.repo)
        elif args.cmd == "check-version":
            v = versions.require_eur110(args.code_sha1, args.sci_sha1)
            print(f"version: {v.name}")
        elif args.cmd == "check-input":
            for n in formats.inspect_path(args.path, args.role):
                print(f"note: {n}")
        elif args.cmd == "check-romfs":
            size = os.path.getsize(args.path)
            sha = _sha256(args.path)
            print(f"{args.name}: {size} bytes, SHA-256 {sha}")
            for w in romfs.decide(args.name, size, sha, args.allow_unknown_romfs):
                print(w)
        elif args.cmd == "manifest":
            entries = [(rel, os.path.getsize(full), _sha256(full)) for rel, full in _walk(args.root)]
            with open(args.out, "w", encoding="utf-8", newline="\n") as f:
                f.write(layout.manifest_text(entries))
        elif args.cmd == "jobs":
            print(resources.choose_jobs(args.cpus, args.mem_gb))
        elif args.cmd == "hdpack-check":
            counts = hdpack.scan_pack(args.pack)
            name = hdpack.safe_name(args.name, os.path.basename(os.path.normpath(args.pack)))
            excl = hdpack.check_excludes(args.exclude_dir)
            print(f"name={name}")
            print("\n".join(hdpack.tool_args(excl)))
            print(f"found: {counts.png} png, {counts.dds} dds, {counts.ktx2} ktx2", file=sys.stderr)
        elif args.cmd == "make-icon":
            ok, note = icon.prepare_icon(args.icon_bin, args.out)
            print(("icon: " if ok else "note: ") + note)
            return 0 if ok else 3
        elif args.cmd == "credits":
            print(messages.credits(), end="")
        elif args.cmd == "final-notice":
            print(messages.final_notice(args.nro), end="")
        else:
            print("usage: python -I -m mh4g_build <command>", file=sys.stderr)
            return 2
    except Refusal as r:
        print(r.text(), file=sys.stderr)
        return r.code
    return 0
