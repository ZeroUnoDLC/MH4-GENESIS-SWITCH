"""Pure helpers of the Windows build: nothing here runs a compiler or reads the game, so the unit tests use synthetic files."""
import hashlib
import os
import posixpath

from . import resources
from .errors import Refusal

JOB_GB = 0.75      # measured: cc1 of devkitA64 16.1 at -O1 on the game's C, working set median 0.47, max 0.69 GB
JOB_MARGIN_GB = 2.0


def pick_jobs(cpus, mem_gb, requested=None):
    cap = resources.choose_jobs(cpus, mem_gb, per_job_gb=JOB_GB, margin_gb=JOB_MARGIN_GB)
    if requested is None:
        return cap
    if requested < 1:
        raise Refusal("the number of jobs must be 1 or more.", "el número de trabajos debe ser 1 o más.")
    return min(int(requested), int(cpus))


def normalise_crlf(root, suffixes=(".c", ".h", ".txt")):
    """CRLF -> LF in the generated text files (Windows Python writes text with CRLF). Returns how many files changed."""
    changed = 0
    for d, _, files in os.walk(root):
        for n in files:
            if not n.lower().endswith(tuple(suffixes)):
                continue
            p = os.path.join(d, n)
            with open(p, "rb") as f:
                data = f.read()
            if b"\r\n" in data:
                with open(p, "wb") as f:
                    f.write(data.replace(b"\r\n", b"\n"))
                changed += 1
    return changed


def card_problem(drive, need_bytes):
    """None when the drive can be the Switch's SD card, or why not: 'fixed', 'empty' (a reader with no card), 'format', 'space'."""
    if drive["kind"] != "removable":
        return "fixed"
    if not drive["fs"]:
        return "empty"
    if drive["fs"].lower() not in ("fat32", "exfat", "fat"):
        return "format"
    return "space" if drive["free"] < need_bytes else None


def eligible_targets(drives, need_bytes):
    """Removable drives with a FAT/exFAT filesystem and enough free space (the Switch's SD card)."""
    return [d for d in drives if card_problem(d, need_bytes) is None]


def looks_like_switch(root):
    """A card that has already been in a Switch with homebrew."""
    return any(os.path.exists(os.path.join(root, n)) for n in ("atmosphere", "hbmenu.nro", "switch", "bootloader", "Nintendo"))


def pick_work(usual, usual_free, drives, need_bytes, name):
    """Where the build works: the usual folder, or the fixed drive with most room when the usual one has not enough."""
    if usual_free >= need_bytes:
        return usual
    roomy = [d for d in drives if d["kind"] == "fixed" and d["free"] >= need_bytes]
    return f"{max(roomy, key=lambda d: d['free'])['letter']}:\\{name}" if roomy else usual


def sd_layout(sd_root):
    j = lambda *a: os.path.join(sd_root, *a)
    return {
        "nro": j("switch", "mh4g-genesis", "mh4g-genesis.nro"),
        "game": j("switch", "mh4g", "native", "game"),
        "user_play": j("switch", "mh4g", "native", "user-play"),
    }


def ensure_user_play(sd_root):
    """Creates an EMPTY user-play only when there is none. An existing one (the player's save) is never touched."""
    p = sd_layout(sd_root)["user_play"]
    if os.path.isdir(p):
        return "kept"
    if os.path.exists(p):
        raise Refusal(f"{p} exists and is not a folder: it is not touched.", f"{p} existe y no es una carpeta: no se toca.")
    os.makedirs(p)
    return "created"


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 22)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def _same(a, b):
    return os.path.isfile(b) and os.path.getsize(a) == os.path.getsize(b) and _sha256(a) == _sha256(b)


def copy_verified(src, dst, log=lambda t: None, every=64 << 20, block=1 << 22, _corrupt=False):
    """Copies one file through `<dst>.part`, saying how far it is, and reads it back: a copy that is not identical is an error."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    part, name, total = dst + ".part", os.path.basename(src), os.path.getsize(src)
    mb = lambda n: -(-n >> 20)
    try:
        h, done, said = hashlib.sha256(), 0, 0
        with open(src, "rb") as a, open(part, "wb") as b:
            while True:
                data = a.read(block)
                if not data:
                    break
                h.update(data)
                b.write(data)
                done += len(data)
                if done - said >= every or (done == total and total >= every):
                    said = done
                    log(f"  copied {name} {mb(done)}/{mb(total)} MB")
            b.flush()
            os.fsync(b.fileno())
        if _corrupt:
            with open(part, "ab") as f:
                f.write(b"!")
        if os.path.getsize(part) != total or _sha256(part) != h.hexdigest():
            raise Refusal(f"the copy of {name} to the SD does not match the original (a bad card or a full one).",
                          f"la copia de {name} a la SD no coincide con el original (tarjeta mala o llena).", key="card-bad")
        os.replace(part, dst)
    except BaseException:
        if os.path.exists(part):
            os.remove(part)
        raise


def sync_game(src, dst, log=lambda t: None, _corrupt=False):
    """Copies the files of the game folder to the target, skipping those already identical there (size and SHA-256).
    Files of the target that are not in the source are left alone. A copy that does not read back identical is an error."""
    os.makedirs(dst, exist_ok=True)
    copied, skipped = [], []
    for name in sorted(os.listdir(src)):
        a, b = os.path.join(src, name), os.path.join(dst, name)
        if not os.path.isfile(a):
            continue
        if _same(a, b):
            skipped.append(name)
            continue
        copy_verified(a, b, log, _corrupt=_corrupt)
        copied.append(name)
    return {"copied": copied, "skipped": skipped}


def link_args(template, mapping):
    return [a.format(**mapping) if "{" in a else a for a in template]


def compile_command(cc, flags, includes, source, obj):
    return [cc] + list(flags) + list(includes) + ["-c", source, "-o", obj]


def is_inside_dir(child, parent):
    from .layout import is_inside
    return is_inside(child, parent)


def member_order(objs):
    """The order of the members of libcode.a, as the Docker tool gives it: every object sorted by name (`ar rcs od/*.o`), and
    pica_native.o added last. The link takes members in archive order, so another order gives a different (equivalent) NRO."""
    base = os.path.basename
    return sorted((o for o in objs if base(o) != "pica_native.o"), key=base) + [o for o in objs if base(o) == "pica_native.o"]
