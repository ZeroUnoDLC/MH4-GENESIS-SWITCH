"""S7-09d part C: packages the Windows program with PyInstaller (onedir) and lays the payload next to it.
Run with a venv that has PyInstaller and Pillow, made with python.org's own Python (nothing is installed system-wide):
  python build_exe.py --snapshot <dir> --prebuilt <dir> --toolchain <dir> --dist <out dir>
Result: <dist>/mh4g-genesis/mh4g-genesis.exe, _internal/, payload/{toolchain,prebuilt,snapshot,notices}.
PyInstaller onedir, not onefile: a onefile program unpacks ~300 MB of toolchain to a temporary folder on every run and is the
form antivirus products flag most; the compiler has to be real files on disk anyway."""
import argparse
import ast
import os
import shutil
import subprocess
import sys

from project_commit import commit_text
from python_origin import official_python, windows_only

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.dirname(HERE)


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


def main():
    ap = argparse.ArgumentParser()
    for a in ("snapshot", "prebuilt", "toolchain", "dist"):
        ap.add_argument("--" + a, required=True)
    ap.add_argument("--work", default=None)
    args = ap.parse_args()
    if not official_python(sys.version):
        sys.exit(f"build_exe: this is not python.org's own Python, the one the notices describe: {sys.version}")
    work = args.work or os.path.join(args.dist, "_pyi-work")
    hidden = stdlib_imports(args.snapshot)
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--console", "--name", "mh4g-genesis",
           "--distpath", args.dist, "--workpath", work, "--specpath", work, "--paths", CORE,
           "--hidden-import", "tkinter", "--hidden-import", "tkinter.ttk", "--hidden-import", "tkinter.scrolledtext",
           "--hidden-import", "tkinter.filedialog", "--hidden-import", "tkinter.messagebox"]
    for m in hidden:
        cmd += ["--hidden-import", m]
    cmd.append(os.path.join(HERE, "mh4g_genesis.py"))
    subprocess.run(cmd, check=True, env=windows_only(os.environ))
    out = os.path.join(args.dist, "mh4g-genesis")
    pl = os.path.join(out, "payload")
    shutil.rmtree(pl, ignore_errors=True)
    shutil.copytree(args.toolchain, os.path.join(pl, "toolchain"))
    shutil.copytree(args.prebuilt, os.path.join(pl, "prebuilt"))
    shutil.copytree(args.snapshot, os.path.join(pl, "snapshot"))
    shutil.copytree(os.path.join(HERE, "notices"), os.path.join(pl, "notices"))
    with open(os.path.join(pl, "notices", "COMMIT.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(commit_text(HERE))
    shutil.rmtree(work, ignore_errors=True)
    total = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs)
    print(f"bundle: {out} ({total / 1048576:.0f} MB; stdlib modules added for the generators: {len(hidden)})")


main()
