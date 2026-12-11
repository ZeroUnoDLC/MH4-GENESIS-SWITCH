"""MH4 Genesis: the Windows program that builds your own copy (S7-09d). No arguments: a small window. With arguments: the CLI.

  mh4g-genesis.exe --base <base .3ds/.cci/.cxi> --update <update .cia> (--out <folder> | --sd <drive, e.g. E:>)
                   [--jobs N] [--allow-unknown-romfs] [--work <folder>] [--keep-work] [--dry-run]

--dry-run checks the files, their integrity and their version, and stops (nothing is built). Exit status: 0 done, 2 refused input,
1 the build failed."""
import argparse
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
if not getattr(sys, "frozen", False):
    sys.path.insert(0, os.path.dirname(HERE))          # tools/mh4g-build, for `mh4g_build`

from mh4g_build import drives, winbuild, winpipe  # noqa: E402
from mh4g_build.errors import Refusal  # noqa: E402

NEED_WORK_BYTES = 6 << 30      # C 0.35 + objects 0.35 + game folder 2.8 + the dump 0.1, with room (an estimate)
NEED_TARGET_BYTES = 3 << 30    # game folder 2.78 GB + NRO 0.14 GB


def payload_dir(arg=None):
    if arg:
        return arg
    for p in (os.path.join(HERE, "payload"), os.path.join(os.path.dirname(HERE), "dist", "payload")):
        if os.path.isdir(p):
            return p
    return os.path.join(HERE, "payload")


def run(args, log=print):
    """Returns the exit status. Raises nothing: refusals are logged and become status 2 (or 1)."""
    if bool(args.out) == bool(args.sd):
        log("error: give exactly one of --out and --sd.")
        return 2
    sd_mode = bool(args.sd)
    target = (args.sd.rstrip("\\/") + "\\") if sd_mode else os.path.abspath(args.out)
    work = os.path.abspath(args.work) if args.work else os.path.join(tempfile.gettempdir(), "mh4g-genesis-work")
    try:
        if sd_mode:
            if not os.path.isdir(target):
                raise Refusal(f"{target} is not a drive that exists.", f"{target} no es una unidad que exista.")
            if drives.free_bytes(target) < NEED_TARGET_BYTES:
                raise Refusal("the SD card has less than 3 GB free.", "la tarjeta SD tiene menos de 3 GB libres.")
        elif winpipe.is_inside_dir(target, payload_dir(args.payload)):
            raise Refusal("the output folder is inside the program's own folder.", "la carpeta de salida está dentro de la del programa.")
        os.makedirs(work, exist_ok=True)
        if drives.free_bytes(work) < NEED_WORK_BYTES:
            raise Refusal(f"the work folder {work} has less than 6 GB free; give another with --work.",
                          f"la carpeta de trabajo {work} tiene menos de 6 GB libres; da otra con --work.")
        b = winbuild.Build(winbuild.Payload(payload_dir(args.payload)), args.base, args.update, work, log=log, jobs=args.jobs,
                           allow_unknown_romfs=args.allow_unknown_romfs)
        if args.dry_run:
            b.validate()
            log(f"dry run: everything checks out; a build would use {b.jobs} compiler jobs ({b.mem_gb:.1f} GB of memory seen).")
            return 0
        b.build(target, sd_mode=sd_mode)
        total = sum(b.t.values())
        log("times: " + ", ".join(f"{k.split(' (')[0]} {v:.0f} s" for k, v in b.t.items()) + f"; total {total:.0f} s")
        return 0
    except Refusal as r:
        log(r.text())
        return r.code
    finally:
        if not args.keep_work and not args.dry_run:
            shutil.rmtree(work, ignore_errors=True)


def parser():
    ap = argparse.ArgumentParser(prog="mh4g-genesis", description=__doc__.split("\n\n")[0])
    ap.add_argument("--base"); ap.add_argument("--update"); ap.add_argument("--out"); ap.add_argument("--sd")
    ap.add_argument("--jobs", type=int); ap.add_argument("--allow-unknown-romfs", action="store_true")
    ap.add_argument("--work"); ap.add_argument("--keep-work", action="store_true"); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--payload", help=argparse.SUPPRESS)
    ap.add_argument("--selftest-gui", action="store_true", help=argparse.SUPPRESS)
    return ap


def utf8_console():
    """The messages carry accents: put the Windows console in UTF-8 and never die on a character it cannot show."""
    try:
        import ctypes
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
    except Exception:
        pass
    for st in (sys.stdout, sys.stderr):
        try:
            st.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main(argv):
    utf8_console()
    args = parser().parse_args(argv)
    if args.selftest_gui or not (args.base or args.update or args.out or args.sd):
        if getattr(sys, "frozen", False) and not args.selftest_gui:
            try:                                  # double-clicked: hide the console window behind the program's own
                import ctypes
                h = ctypes.windll.kernel32.GetConsoleWindow()
                if h:
                    ctypes.windll.user32.ShowWindow(h, 0)
            except Exception:
                pass
        from mh4g_build import gui
        return gui.main(args, run, payload_dir(args.payload))
    if not (args.base and args.update):
        print("error: give --base and --update (or run without arguments for the window).")
        return 2
    return run(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
