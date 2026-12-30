"""MH4 Genesis: the Windows program that builds your own copy (S7-09d, S7-10). mh4g-genesis.exe is the guided window; the same
work from a command line is mh4g-genesis-cli.exe:

  mh4g-genesis-cli.exe --base <base .3ds/.cci/.cxi> --update <update .cia> (--out <folder> | --sd <drive, e.g. E:>)
                       [--textures <folder, .zip or .hdpk>] [--jobs N] [--allow-unknown-romfs] [--work <folder>] [--dry-run]
  mh4g-genesis-cli.exe --textures-only --textures <folder, .zip or .hdpk> (--out <folder> | --sd <drive>)

--dry-run checks the files, their integrity and their version, and stops (nothing is built). Exit status: 0 done, 2 refused input,
1 the build failed."""
import argparse
import os
import shutil
import sys
import tempfile
import time
import traceback

HERE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
if not getattr(sys, "frozen", False):
    sys.path.insert(0, os.path.dirname(HERE))          # tools/mh4g-build, for `mh4g_build`

from mh4g_build import VERSION, drives, textures, winbuild, winpipe  # noqa: E402
from mh4g_build.errors import Refusal  # noqa: E402
from mh4g_build.runner import Runner  # noqa: E402

NEED_WORK_BYTES = 6 << 30      # C 0.35 + objects 0.35 + game folder 2.8 + the dump 0.1, with room (an estimate)
NEED_TARGET_BYTES = 3 << 30    # game folder 2.78 GB + NRO 0.14 GB
WORK_NAME = "mh4g-genesis-work"
WORK_MARK = ".mh4g-genesis-work"


def payload_dir(arg=None):
    if arg:
        return arg
    for p in (os.path.join(HERE, "payload"), os.path.join(os.path.dirname(HERE), "dist", "payload")):
        if os.path.isdir(p):
            return p
    return os.path.join(HERE, "payload")


class Work:
    """The folder of the intermediate files. It is emptied at the end, so one that holds anything else is never taken."""

    def __init__(self, path, keep):
        self.path, self.keep, self.made = path, keep, not os.path.isdir(path)
        ours = os.path.basename(path) == WORK_NAME or os.path.exists(os.path.join(path, WORK_MARK))
        if not self.made and os.listdir(path) and not ours:
            raise Refusal(f"the work folder {path} is not empty, and it is deleted at the end: give an empty or a new one.",
                          f"la carpeta de trabajo {path} no está vacía, y se borra al terminar: da una vacía o una nueva.", key="work-not-empty")
        self.made = self.made or ours
        os.makedirs(path, exist_ok=True)
        open(os.path.join(path, WORK_MARK), "w").close()

    def clean(self):
        if self.keep:
            return
        for n in os.listdir(self.path):
            p = os.path.join(self.path, n)
            for _ in range(5):                         # a program that was just stopped may still be letting go of its files
                shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) else os.remove(p)
                if not os.path.exists(p):
                    break
                time.sleep(0.5)
        if self.made and not os.listdir(self.path):
            os.rmdir(self.path)


def _file_system(root):
    letter = os.path.splitdrive(root)[0][:1].upper()
    return next((d["fs"] for d in drives.list_drives() if d["letter"] == letter), "")


def _surprise(e):
    """Any other error, as a refusal the player can read; the details stay in the log."""
    if isinstance(e, OSError) and (e.errno == 28 or getattr(e, "winerror", 0) in (39, 112)):
        return Refusal("a disk filled up (this PC's or the card).", "se llenó un disco (el de esta PC o la tarjeta).", code=1, key="disk-full")
    if isinstance(e, OSError):
        return Refusal(f"Windows could not read or write a file: {e}", f"Windows no pudo leer o escribir un archivo: {e}", code=1, key="disk")
    return Refusal(f"unexpected error: {type(e).__name__}: {e}", f"error inesperado: {type(e).__name__}: {e}", code=1, key="surprise")


def run(args, log=print, refused=None, runner=None):
    """Returns the exit status. Refusals are logged, given to `refused` and become status 2 (or 1). Only the player's own
    cancellation (runner.Cancelled) gets out, after the work folder is cleaned."""
    runner = runner or Runner()
    if bool(args.out) == bool(args.sd):
        log("error: give exactly one of --out and --sd.")
        return 2
    if args.textures_only and not args.textures:
        log("error: --textures-only needs --textures.")
        return 2
    sd_mode, work = bool(args.sd), None
    target = (args.sd.rstrip("\\/") + "\\") if sd_mode else os.path.abspath(args.out)
    card = target if sd_mode else os.path.join(target, "sd")
    game = not args.textures_only
    try:
        pack = textures.examine(args.textures, args.exclude_dir) if args.textures else None
        if pack:
            textures.check_room_for_another(card, pack.name, args.replace_textures)
        need_target = (NEED_TARGET_BYTES if game else 0) + (pack.estimate if pack else 0)
        if sd_mode:
            if not os.path.isdir(target):
                raise Refusal(f"{target} is not a drive that exists.", f"{target} no es una unidad que exista.", key="sd-gone")
            if drives.free_bytes(target) < need_target:
                gb = need_target / (1 << 30)
                raise Refusal(f"the SD card has less than {gb:.1f} GB free.", f"la tarjeta SD tiene menos de {gb:.1f} GB libres.", key="sd-space")
        elif winpipe.is_inside_dir(target, payload_dir(args.payload)):
            raise Refusal("the output folder is inside the program's own folder.", "la carpeta de salida está dentro de la del programa.")
        need = max(NEED_WORK_BYTES if game else 0, pack.needs_bytes if pack else 0)
        if args.work:
            place = os.path.abspath(args.work)
        else:
            usual = os.path.join(tempfile.gettempdir(), WORK_NAME)
            place = winpipe.pick_work(usual, drives.free_bytes(tempfile.gettempdir()), drives.list_drives(), need, WORK_NAME)
        work = Work(place, args.keep_work)
        runner.temp = os.path.join(place, "tmp")
        if drives.free_bytes(place) < need:
            gb = need / (1 << 30)
            raise Refusal(f"the work folder {place} has less than {gb:.1f} GB free; make room or give another with --work.",
                          f"la carpeta de trabajo {place} tiene menos de {gb:.1f} GB libres; haz lugar o da otra con --work.", key="work-space")
        payload, times = winbuild.Payload(payload_dir(args.payload)), {}
        if game:
            b = winbuild.Build(payload, args.base, args.update, place, log=log, jobs=args.jobs,
                               allow_unknown_romfs=args.allow_unknown_romfs, runner=runner)
            if args.dry_run:
                b.validate()
                log(f"dry run: everything checks out; a build would use {b.jobs} compiler jobs ({b.mem_gb:.1f} GB of memory seen).")
            else:
                b.build(target, sd_mode=sd_mode)
                times.update(b.t)
        if pack and args.dry_run:
            log(f"dry run: the texture pack has {pack.textures} textures and would take about {pack.estimate >> 20} MB.")
        elif pack:
            t0 = time.time()
            log("== the HD textures")
            _textures(args, pack, payload, card, place, log, runner)
            if not sd_mode:
                winbuild.write_manifest(target)
            times["the HD textures"] = time.time() - t0
        if times:
            log("times: " + ", ".join(f"{k.split(' (')[0]} {v:.0f} s" for k, v in times.items()) + f"; total {sum(times.values()):.0f} s")
        return 0
    except Refusal as r:
        said = r
    except Exception as e:
        log(traceback.format_exc().rstrip())
        said = _surprise(e)
    finally:
        if work:
            try:
                work.clean()
            except OSError as e:
                log(f"note: the work folder could not be emptied ({e}); it can be deleted by hand.")
    log(said.text())
    if refused:
        refused(said)
    return said.code


def _textures(args, pack, payload, card, work, log, runner):
    log(f"texture pack: {pack.textures} textures" + "".join(f", {n} not used ({why})" for why, n in sorted(pack.ignored.items())))
    hdpk = pack.source
    if pack.kind != "hdpk":
        if not os.path.isfile(payload.converter):
            raise Refusal("this installation is incomplete (missing: the texture converter). Install the program again.",
                          "esta instalación está incompleta (falta el conversor de texturas). Instala el programa de nuevo.", code=1, key="incomplete")
        if not args.keep_work:                         # the game's own intermediate files are not needed any more
            for n in os.listdir(work):
                shutil.rmtree(os.path.join(work, n), ignore_errors=True)
        folder = textures.folder_of(pack)
        if textures.needs_stage(pack):
            folder = textures.stage(pack, os.path.join(work, "pack"), log)
        hdpk = textures.convert([payload.converter], folder, os.path.join(work, pack.name + ".hdpk"), log, runner, args.exclude_dir)
    os.makedirs(card, exist_ok=True)
    where = textures.install(hdpk, card, pack.name, args.replace_textures, log, fat32=_file_system(card).lower() == "fat32")
    log(f"textures: {where} ({os.path.getsize(where)} bytes)")


def parser():
    ap = argparse.ArgumentParser(prog="mh4g-genesis-cli", description=__doc__.split("\n\n")[0], epilog="Version " + VERSION)
    ap.add_argument("--base"); ap.add_argument("--update"); ap.add_argument("--out"); ap.add_argument("--sd")
    ap.add_argument("--textures", help="an HD texture pack for Azahar/Citra: its folder, its .zip, or a converted .hdpk")
    ap.add_argument("--textures-only", action="store_true", help="only convert and copy the textures")
    ap.add_argument("--replace-textures", action="store_true", help="remove another .hdpk that is already there")
    ap.add_argument("--exclude-dir", action="append", default=[], metavar="NAME", help="leave out a folder of the pack")
    ap.add_argument("--jobs", type=int); ap.add_argument("--allow-unknown-romfs", action="store_true")
    ap.add_argument("--work"); ap.add_argument("--keep-work", action="store_true"); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--version", action="version", version=VERSION)
    ap.add_argument("--lang", choices=("es", "en"), help="the window's language (default: Windows')")
    ap.add_argument("--payload", help=argparse.SUPPRESS)
    ap.add_argument("--selftest-gui", action="store_true", help=argparse.SUPPRESS)
    return ap


def utf8_console():
    """The messages carry accents: put the Windows console in UTF-8 and never die on a character it cannot show."""
    if sys.stdout is None or sys.stderr is None:       # the window's own program has no console at all
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
        return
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
    windowed = sys.stdout is None or os.path.basename(sys.executable).lower() == "mh4g-genesis.exe"
    utf8_console()
    args = parser().parse_args(argv)
    if windowed or args.selftest_gui or not (args.base or args.update or args.out or args.sd or args.textures):
        from mh4g_build import gui
        return gui.main(args, run, payload_dir(args.payload))
    if not args.textures_only and not (args.base and args.update):
        print("error: give --base and --update (or run without arguments for the window).")
        return 2
    return run(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
