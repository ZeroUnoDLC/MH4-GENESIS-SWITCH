"""Which Python the Windows program is packaged with: only python.org's own build, the one notices/ describes and carries the licence of.
Another distribution's (Anaconda, conda-forge, uv) brings its own DLLs under its own terms."""
import re


def official_python(version):
    """sys.version of python.org's Windows installer, such as '3.13.9 (tags/v3.13.9:8183fa5, Oct 14 2025, 14:09:13) [MSC v.1944 ...]'."""
    return re.match(r"(\d+\.\d+\.\d+) \(tags/v\1:[0-9a-f]+, .*\) \[MSC ", version) is not None


def windows_only(environ):
    """The environment with only Windows in PATH. PyInstaller looks for DLLs in PATH: with Anaconda there it took its ucrtbase.dll and 39
    api-ms-win-*.dll, which Windows 10 and 11 already have."""
    env = {k: v for k, v in environ.items() if k.upper() != "PATH"}
    root = next(v for k, v in environ.items() if k.upper() == "SYSTEMROOT")
    env["PATH"] = root + "\\System32;" + root
    return env
