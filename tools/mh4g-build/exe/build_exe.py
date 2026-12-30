"""S7-09d part C, S7-10: packages the Windows program with PyInstaller (onedir) and lays the payload next to it.
Run with a venv that has PyInstaller and Pillow, made with python.org's own Python (nothing is installed system-wide):
  python build_exe.py --snapshot <dir> --prebuilt <dir> --toolchain <dir> --hdpack <dir of make_hdpack_exe.sh> --dist <out dir>
Result: <dist>/mh4g-genesis/{mh4g-genesis.exe (the window), mh4g-genesis-cli.exe (the command line)}, _internal/ (shared by both),
payload/{toolchain,prebuilt,snapshot,hdpack,notices}; and <dist>/installer-art, the images installer.iss takes.
PyInstaller onedir, not onefile: a onefile program unpacks ~300 MB of toolchain to a temporary folder on every run and is the
form antivirus products flag most; the compiler has to be real files on disk anyway."""
import argparse
import ast
import os
import shutil
import subprocess
import sys

from project_commit import PAGE, commit_text
from python_origin import official_python, windows_only

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.dirname(HERE)
sys.path.insert(0, CORE)
from mh4g_build import VERSION, theme  # noqa: E402

# Two programs over one set of files: the window has no console at all (a hidden one still flashes, and Windows Terminal does not
# hide it), and the command line needs one.
SPEC = """
a = Analysis([{entry!r}], pathex=[{core!r}], hiddenimports={hidden!r}, datas=[({logo!r}, "assets")], excludes={left_out!r})
pyz = PYZ(a.pure)
common = dict(exclude_binaries=True, icon={icon!r}, version={version!r}, upx=False)
window = EXE(pyz, a.scripts, [], name="mh4g-genesis", console=False, **common)
line = EXE(pyz, a.scripts, [], name="mh4g-genesis-cli", console=True, **common)
coll = COLLECT(window, line, a.binaries, a.datas, name="mh4g-genesis", upx=False)
"""
# Pillow's font library: the program draws no text with it, and it carries Raqm, whose licence Pillow's own file does not have.
LEFT_OUT = ["PIL._imagingft"]
# Every library the notices were written for. A new one stops the build until its licence is there (tests/test_notices.py).
REVIEWED = set("""vcruntime140 vcruntime140_1 _bz2 _ctypes _decimal _elementtree _hashlib _lzma _multiprocessing _queue _socket _ssl _tkinter _uuid _wmi
    libcrypto-3 libffi-8 libssl-3 pyexpat python313 select tcl86t tk86t unicodedata zlib1 _avif _imaging _imagingcms _imagingtk _webp""".split())
VERSION_INFO = """VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3f, flags=0, OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
  kids=[StringFileInfo([StringTable("040904B0", [
      StringStruct("CompanyName", "ZeroUnoDLC"), StringStruct("ProductName", "MH4 Genesis"), StringStruct("ProductVersion", "{v}"),
      StringStruct("FileDescription", "MH4 Genesis (modified): builds your own copy"), StringStruct("FileVersion", "{v}"),
      StringStruct("LegalCopyright", "GPL-3.0-or-later; see payload/notices"), StringStruct("Comments", "{page}")])]),
    VarFileInfo([VarStruct("Translation", [0x409, 1200])])])
"""


def stdlib_imports(root):
    mods = set()
    for d, _, files in os.walk(root):
        for f in files:
            if f.endswith(".py"):
                try:
                    t = ast.parse(open(os.path.join(d, f), encoding="utf-8").read())
                except SyntaxError:
                    continue
                for n in ast.walk(t):
                    if isinstance(n, ast.Import):
                        mods |= {a.name.split(".")[0] for a in n.names}
                    elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                        mods.add(n.module.split(".")[0])
    return sorted(m for m in mods if m in sys.stdlib_module_names)


def not_reviewed(internal):
    names = {f.split(".")[0].lower() for _, _, fs in os.walk(internal) for f in fs if f.lower().endswith((".dll", ".pyd"))}
    return sorted(names - REVIEWED)


def main():
    ap = argparse.ArgumentParser()
    for a in ("snapshot", "prebuilt", "toolchain", "hdpack", "dist"):
        ap.add_argument("--" + a, required=True)
    ap.add_argument("--work", default=None)
    args = ap.parse_args()
    if not official_python(sys.version):
        sys.exit(f"build_exe: this is not python.org's own Python, the one the notices describe: {sys.version}")
    work = args.work or os.path.join(args.dist, "_pyi-work")
    hidden = stdlib_imports(args.snapshot) + ["tkinter", "tkinter.ttk", "tkinter.scrolledtext", "tkinter.filedialog", "tkinter.messagebox"]
    os.makedirs(work, exist_ok=True)
    at = lambda n: os.path.abspath(os.path.join(work, n))
    theme.write_ico(at("mh4g-genesis.ico"))
    numbers = tuple(int(n) for n in VERSION.split(".")) + (0,)
    with open(at("version.txt"), "w", encoding="utf-8") as f:
        f.write(VERSION_INFO.format(numbers=numbers, v=VERSION, page=PAGE))
    with open(at("mh4g-genesis.spec"), "w", encoding="utf-8") as f:
        f.write(SPEC.format(entry=os.path.join(HERE, "mh4g_genesis.py"), core=CORE, hidden=hidden, logo=theme.logo_path(),
                            icon=at("mh4g-genesis.ico"), version=at("version.txt"), left_out=LEFT_OUT))
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--distpath", args.dist, "--workpath", work, at("mh4g-genesis.spec")],
                   check=True, env=windows_only(os.environ))
    out = os.path.join(args.dist, "mh4g-genesis")
    new = not_reviewed(os.path.join(out, "_internal"))
    if new:
        sys.exit(f"build_exe: libraries the notices do not cover yet: {', '.join(new)}")
    pl = os.path.join(out, "payload")
    shutil.rmtree(pl, ignore_errors=True)
    shutil.copytree(args.toolchain, os.path.join(pl, "toolchain"))
    shutil.copytree(args.prebuilt, os.path.join(pl, "prebuilt"))
    shutil.copytree(args.snapshot, os.path.join(pl, "snapshot"))
    shutil.copytree(args.hdpack, os.path.join(pl, "hdpack"))
    shutil.copytree(os.path.join(HERE, "notices"), os.path.join(pl, "notices"))
    with open(os.path.join(pl, "notices", "COMMIT.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(commit_text(HERE))
    art = os.path.join(args.dist, "installer-art")
    os.makedirs(art, exist_ok=True)
    shutil.copy(at("mh4g-genesis.ico"), art)
    theme.write_installer_art(art)
    shutil.rmtree(work, ignore_errors=True)
    total = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs)
    print(f"bundle: {out} ({total / 1048576:.0f} MB; version {VERSION})")


if __name__ == "__main__":
    main()
