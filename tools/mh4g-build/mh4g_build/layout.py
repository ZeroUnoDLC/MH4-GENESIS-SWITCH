"""The output folder: a mirror of the SD's root, and the checks on where it may be."""
import posixpath
import re

from .errors import Refusal


def _norm(p):
    s = p.replace("\\", "/")
    windows = re.match(r"^[A-Za-z]:", s) is not None
    s = posixpath.normpath(s)
    return s.lower() if windows else s


def is_inside(child, parent):
    c, p = _norm(child), _norm(parent)
    if c == p:
        return True
    return c.startswith(p.rstrip("/") + "/")


def check_out(out, repo):
    if is_inside(out, repo):
        raise Refusal(
            f"the output folder {out} is inside the repository checkout {repo}: the files made from your game "
            "must never end up in Git. Choose a folder outside the repository.",
            f"la carpeta de salida {out} está dentro del repositorio {repo}: lo que sale de tu juego no puede "
            "terminar en Git. Elige una carpeta fuera del repositorio.")


def paths(out):
    sd = posixpath.join(out, "sd")
    return {
        "sd": sd,
        "nro": posixpath.join(sd, "switch", "mh4g-genesis", "mh4g-genesis.nro"),
        "game": posixpath.join(sd, "switch", "mh4g", "native", "game"),
        "user_play": posixpath.join(sd, "switch", "mh4g", "native", "user-play"),
        "manifest": posixpath.join(out, "MANIFEST.txt"),
    }


def manifest_text(entries):
    """entries: (relative path, size, sha256). Names, sizes and hashes only: never content."""
    lines = [f"{sha}  {size}  {name}" for name, size, sha in sorted(entries)]
    return "\n".join(lines) + "\n"
