"""The Windows build, with no Docker: the steps that depend on the player's game, run on the player's PC with the payload that
travels with the .exe (a trimmed devkitA64 r30, the game-free prebuilt libraries, patched snapshots of the Python generators).

payload/
  toolchain/{devkitA64,libnx,tools/bin}   GCC 16.1.0, binutils 2.46, newlib, libnx 4.12.0, nacptool, elf2nro
  prebuilt/{lib,nxvk,obj,link.json}       the runtime, NXVK and the runner's objects: built by us, no game content
  snapshot/{mh4u,native,mh4n}             tools/ and config/ of the pinned commits with our patches (Python sources)
  hdpack/mh4n_hdpack.exe                  the texture converter, built by us from the same runtime (textures.py runs it)
  notices/                                licences, credits, the source offer
"""
import concurrent.futures
import glob
import hashlib
import json
import os
import runpy
import shutil
import sys
import tempfile
import time

from . import formats, icon, layout, messages, romfs, versions, winpipe
from .errors import Refusal
from .runner import Runner

COMPILE_FLAGS = ("-march=armv8-a+crc+crypto -mtune=cortex-a57 -mtp=soft -fPIE -ffunction-sections -D__SWITCH__ -O1 "
                 "-ffp-contract=off -frounding-math -fno-strict-aliasing -fwrapv -w -fno-lto -std=gnu11 "
                 "-DRC_NATIVE -DRC_STATIC_CODE -DRC_PREEMPT_DIRECT").split()
GAME_FILES = ("code.bin", "exheader.bin", "icon.bin", "romfs.bin", "update_romfs.bin")
_TOOL_MODULES = ("exheader", "extract_ncch", "blz", "codebin2elf", "recompile", "recomp", "build_game", "code_mods", "mods",
                 "version_map", "build_function_table", "sevenzip", "mt_dti", "romfs_image", "prepare_game", "verify_ncch",
                 "pica_native", "icon", "update")


class Payload:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.toolchain = os.path.join(self.root, "toolchain")
        self.prebuilt = os.path.join(self.root, "prebuilt")
        self.snapshot = os.path.join(self.root, "snapshot")
        self.notices = os.path.join(self.root, "notices")
        self.converter = os.path.join(self.root, "hdpack", "mh4n_hdpack.exe")

    def check(self):
        need = [os.path.join(self.toolchain, "devkitA64", "bin", "aarch64-none-elf-gcc.exe"),
                os.path.join(self.prebuilt, "link.json"), os.path.join(self.snapshot, "mh4u", "tools", "verify_ncch.py"),
                os.path.join(self.snapshot, "native", "tools", "native", "prepare_game.py"),
                os.path.join(self.snapshot, "mh4n", "tools", "pica_native.py"), os.path.join(self.snapshot, "emit_game.py")]
        missing = [p for p in need if not os.path.exists(p)]
        if missing:
            raise Refusal("this installation is incomplete (missing: " + ", ".join(os.path.basename(m) for m in missing) +
                          "). Install the program again.",
                          "esta instalación está incompleta. Instala el programa de nuevo.", code=1, key="incomplete")

    def env(self):
        e = dict(os.environ)
        e["DEVKITPRO"] = self.toolchain.replace("\\", "/")
        e["PATH"] = os.path.join(self.toolchain, "devkitA64", "bin") + os.pathsep + e.get("PATH", "")
        return e


def run_tool(tooldir, script, argv, log, quiet=False):
    """Runs one of the snapshot's Python scripts in this process, as `__main__`, with its own tools folder first on sys.path.
    The three snapshots hold different versions of modules with the same name (exheader, extract_ncch...): the cache is purged
    around each run."""
    def purge():
        for n in list(sys.modules):
            if n.split(".")[0] in _TOOL_MODULES:
                del sys.modules[n]
    purge()
    old_path, old_argv = list(sys.path), list(sys.argv)
    sys.path.insert(0, tooldir)
    sys.argv = [script] + list(argv)
    import contextlib
    import io
    sink = io.StringIO()
    try:
        with (contextlib.redirect_stdout(sink) if quiet else contextlib.nullcontext()):
            runpy.run_path(script, run_name="__main__")
        rc = 0
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        if isinstance(e.code, str):
            log(e.code)
    except Exception as e:                     # a tool that dies (a truncated dump...) is a failed step, not a crash of the program
        rc = 1
        sink.write(f"{type(e).__name__}: {e}\n")
        if not quiet:
            log(f"{type(e).__name__}: {e}")
    finally:
        sys.path[:] = old_path
        sys.argv[:] = old_argv
        purge()
    if quiet and rc != 0:
        for line in sink.getvalue().splitlines()[-6:]:
            log(line)
    return rc


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 22)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def sha1_code_and_sci(tooldir, dump):
    """SHA-1 of the update's decompressed .code and of the first 64 bytes of its exheader (what versions.json lists)."""
    sys.path.insert(0, tooldir)
    try:
        for n in list(sys.modules):
            if n.split(".")[0] in _TOOL_MODULES:
                del sys.modules[n]
        import codebin2elf
        import exheader as exh
        with open(os.path.join(dump, "exheader.bin"), "rb") as f:
            raw = f.read()
        with open(os.path.join(dump, "code.bin"), "rb") as f:
            code = codebin2elf.load_code(exh.parse(raw), f.read())
        return hashlib.sha1(code).hexdigest(), hashlib.sha1(raw[:exh.SCI_SIZE]).hexdigest()
    finally:
        sys.path.remove(tooldir)
        for n in list(sys.modules):
            if n.split(".")[0] in _TOOL_MODULES:
                del sys.modules[n]


def compile_all(cc, sources, objdir, jobs, env, includes, log, runner=None):
    runner = runner or Runner()
    os.makedirs(objdir, exist_ok=True)
    t0 = time.time()

    def one(src):
        obj = os.path.join(objdir, os.path.splitext(os.path.basename(src))[0] + ".o")
        cmd = winpipe.compile_command(cc, COMPILE_FLAGS, includes, src, obj)
        rc, out = runner.run(cmd, env=env)
        return src, rc, out[-400:]

    fails = []
    ex = concurrent.futures.ThreadPoolExecutor(jobs)
    try:
        for i, (src, rc, err) in enumerate(ex.map(one, sources), 1):
            if rc:
                fails.append((src, err))
            if i % 20 == 0 or i == len(sources):
                log(f"  compiled {i}/{len(sources)} ({time.time() - t0:.0f} s)")
    finally:
        ex.shutdown(cancel_futures=True)
    if fails:
        raise Refusal(f"the compiler failed on {len(fails)} file(s), first: {os.path.basename(fails[0][0])}: {fails[0][1]}",
                      f"el compilador falló en {len(fails)} archivo(s).", code=1, key="compile")
    return sorted(glob.glob(os.path.join(objdir, "*.o")))


class Build:
    def __init__(self, payload, base, update, work, log=print, jobs=None, allow_unknown_romfs=False, mem_gb=None,
                 runner=None):
        self.p, self.base, self.update, self.work = payload, base, update, os.path.abspath(work)
        self.log, self.allow = log, allow_unknown_romfs
        self.cpus = os.cpu_count() or 2
        self.mem_gb = mem_gb if mem_gb is not None else _total_memory_gb()
        self.jobs = winpipe.pick_jobs(self.cpus, self.mem_gb, jobs)
        self.t = {}
        self.runner = runner or Runner()
        self.icon_jpg = None

    def step(self, name):
        self.log(f"== {name}")
        self._t0 = time.time()
        self._name = name

    def end(self):
        self.t[self._name] = time.time() - self._t0

    def validate(self):
        """Everything that can refuse, before anything is built: formats, integrity, the version of the update."""
        self.p.check()
        self.log(messages.credits().rstrip())
        self.step("inputs (hashes and sizes only)")
        for path, role in ((self.base, "base"), (self.update, "update")):
            for n in formats.inspect_path(path, role):
                self.log(f"note: {n}")
        vt = os.path.join(self.p.snapshot, "mh4u", "tools")
        for path in (self.base, self.update):
            rc = run_tool(vt, os.path.join(vt, "verify_ncch.py"), [path], log=self.log, quiet=True)
            if rc != 0:
                name = os.path.basename(path)
                raise Refusal(f"{name} is damaged or incomplete (its own checksums do not match): nothing was built. "
                              "There is no flag to skip this check.",
                              f"{name} está dañado o incompleto (no coinciden sus propias sumas de control): no se construyó nada.",
                              key="integrity")
            self.log(f"integrity ok ({os.path.getsize(path)} bytes)")
        self.end()
        self.step("version")
        dump = os.path.join(self.work, "dump")
        shutil.rmtree(dump, ignore_errors=True)
        os.makedirs(dump)
        rc = run_tool(vt, os.path.join(vt, "extract_ncch.py"), [self.update, "-o", dump], log=self.log, quiet=True)
        if rc != 0:
            raise Refusal("the update could not be read (is it a decrypted .cia?).", "no se pudo leer la actualización.")
        code_sha1, sci_sha1 = sha1_code_and_sci(vt, dump)
        self.log(f"code_sha1={code_sha1} sci_sha1={sci_sha1}")
        v = versions.require_eur110(code_sha1, sci_sha1)
        self.log(f"version: {v.name}")
        self.end()
        self.dump = dump
        return v

    def build(self, final_root, sd_mode=False):
        """final_root: the SD card's root (sd_mode) or the output folder (it gets sd/ and MANIFEST.txt)."""
        self.validate()
        os.makedirs(self.work, exist_ok=True)
        game = os.path.join(self.work, "game")
        env = self.p.env()
        nt = os.path.join(self.p.snapshot, "native", "tools")
        self.step("the game folder (prepare_game)")
        shutil.rmtree(game, ignore_errors=True)
        rc = run_tool(nt, os.path.join(nt, "native", "prepare_game.py"), ["--base", self.base, "--update", self.update, "-o", game],
                      self.log)
        if rc != 0 or not os.path.isfile(os.path.join(game, "romfs.bin")):
            raise Refusal("the game folder could not be made from these files.", "no se pudo armar la carpeta del juego.", code=1)
        for n, size in (("romfs.bin", None), ("update_romfs.bin", None)):
            path = os.path.join(game, n)
            sha = sha256_file(path)
            self.log(f"{n}: {os.path.getsize(path)} bytes, SHA-256 {sha}")
            for w in romfs.decide(n, os.path.getsize(path), sha, self.allow):
                self.log(w)
        for extra in ("info.txt",):
            if os.path.exists(os.path.join(game, extra)):
                os.remove(os.path.join(game, extra))
        self.end()

        self.step("the game's C (translator + patch 0004)")
        csrc = os.path.join(self.work, "gen")
        shutil.rmtree(csrc, ignore_errors=True)
        mt = os.path.join(self.p.snapshot, "mh4u", "tools")
        rc = run_tool(mt, os.path.join(self.p.snapshot, "emit_game.py"), [mt, self.dump, csrc], self.log)
        if rc != 0:
            raise Refusal("the translator failed.", "el traductor falló.", code=1)
        n = winpipe.normalise_crlf(os.path.join(csrc, "src"))
        self.log(f"line endings: {n} file(s) changed from CRLF to LF")
        self.end()

        self.step("the PICA programs")
        pt = os.path.join(self.p.snapshot, "mh4n", "tools")
        picac = os.path.join(csrc, "src", "pica_native.c")
        rc = run_tool(pt, os.path.join(pt, "pica_native.py"), ["--romfs", os.path.join(game, "romfs.bin"), "-o", picac], self.log)
        if rc != 0:
            raise Refusal("the PICA table could not be made.", "no se pudo hacer la tabla de PICA.", code=1)
        self.end()

        self.step(f"the game's code for the console ({self.jobs} jobs; {self.mem_gb:.1f} GB of memory seen)")
        rt = os.path.join(pt, "recomp", "runtime")
        sources = sorted(glob.glob(os.path.join(csrc, "src", "*.c"))) + [os.path.join(rt, "rc_dll.c")]
        cc = os.path.join(self.p.toolchain, "devkitA64", "bin", "aarch64-none-elf-gcc.exe")
        objs = compile_all(cc, sources, os.path.join(self.work, "obj"), self.jobs, env,
                           ["-I" + rt, "-I" + os.path.join(csrc, "src")], self.log, self.runner)
        objs = winpipe.member_order(objs)
        self.log(f"{len(objs)} objects")
        self.end()

        self.step("the NRO")
        ok, note = icon.prepare_icon(os.path.join(game, "icon.bin"), os.path.join(self.work, "icon.jpg"))
        self.log(("icon: " if ok else "note: ") + note)
        self.icon_jpg = os.path.join(self.work, "icon.jpg") if ok else None
        ar = os.path.join(self.p.toolchain, "devkitA64", "bin", "aarch64-none-elf-ar.exe")
        libcode = os.path.join(self.work, "libcode.a")
        if os.path.exists(libcode):
            os.remove(libcode)
        for i in range(0, len(objs), 60):                       # keep the command line short
            self._must([ar, "qcD", libcode] + objs[i:i + 60], env)
        self._must([ar, "sD", libcode], env)
        nro = self.link(libcode, env)
        self.end()

        self.step("writing the result")
        if sd_mode:
            sd = final_root
            res = None
        else:
            sd = os.path.join(final_root, "sd")
            os.makedirs(sd, exist_ok=True)
        lay = winpipe.sd_layout(sd)
        os.makedirs(os.path.dirname(lay["nro"]), exist_ok=True)
        winpipe.copy_verified(nro, lay["nro"], self.log)
        res = winpipe.sync_game(game, lay["game"], self.log)
        self.log(f"game folder: {len(res['copied'])} file(s) copied, {len(res['skipped'])} already identical")
        self.log(f"user-play: {winpipe.ensure_user_play(sd)}")
        if not sd_mode:
            write_manifest(final_root)
        self.end()
        self.log(messages.final_notice("switch/mh4g-genesis/mh4g-genesis.nro"))
        return lay["nro"]

    def _must(self, cmd, env):
        """A program of the toolchain that has to work; when it does not, its last words go to the log."""
        rc, out = self.runner.run(cmd, env=env)
        if rc:
            name = os.path.basename(cmd[0])
            for line in out.splitlines()[-12:]:
                self.log(line)
            raise Refusal(f"{name} failed (status {rc}).", f"{name} falló (estado {rc}).", code=1, key="compile")

    def link(self, libcode, env):
        tc = self.p.toolchain.replace("\\", "/")
        spec = json.load(open(os.path.join(self.p.prebuilt, "link.json"), encoding="utf-8"))
        # the program's module name (hbmenu, crash reports) is taken from the ELF's file name: keep the one of the Docker build
        os.makedirs(os.path.join(self.work, "bin"), exist_ok=True)
        elf = os.path.join(self.work, "bin", "mh4u_native_runner_nx.elf")
        nro = os.path.join(self.work, "bin", "mh4u_native_runner.nro")
        nacp = os.path.join(self.work, "runner.nacp")
        m = {"TOOLCHAIN": tc, "PREBUILT": self.p.prebuilt.replace("\\", "/"), "LIBCODE": libcode.replace("\\", "/"),
             "ELF": elf.replace("\\", "/"), "NACP": nacp.replace("\\", "/"), "NRO": nro.replace("\\", "/")}
        self._must(winpipe.link_args(spec["link"], m), env)
        self._must(winpipe.link_args(spec["nacp"], m), env)
        e2n = winpipe.link_args(spec["elf2nro"], m)
        if self.icon_jpg:
            e2n = ["--icon=" + self.icon_jpg.replace("\\", "/") if a.startswith("--icon=") else a for a in e2n]
        self._must(e2n, env)
        self.log(f"NRO: {os.path.getsize(nro)} bytes; ELF: {os.path.getsize(elf)} bytes")
        return nro


def write_manifest(final_root):
    sd, entries = os.path.join(final_root, "sd"), []
    for d, _, files in os.walk(sd):
        for f in files:
            full = os.path.join(d, f)
            entries.append((os.path.relpath(full, sd).replace(os.sep, "/"), os.path.getsize(full), sha256_file(full)))
    with open(os.path.join(final_root, "MANIFEST.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(layout.manifest_text(entries))


def _total_memory_gb():
    try:
        import ctypes

        class MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong), ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
        s = MS()
        s.dwLength = ctypes.sizeof(MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
        return s.ullTotalPhys / (1 << 30)
    except Exception:
        return 8.0
