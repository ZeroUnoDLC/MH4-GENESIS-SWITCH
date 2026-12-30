"""HD texture packs on Windows, with no Docker: a folder, a .zip or an already converted .hdpk, checked by its names before
anything is written, converted with mh4n_hdpack.exe and put where the game looks for it.

The rules about names are the converter's own (native/src/hdpack/pack.cpp of the pinned runtime, which follows Azahar's):
  tex1_<width>x<height>_<hash>_<format><anything>.png   in any folder, however deep
  .dds only when a pack.json says "skip_mipmap": false; .ktx/.ktx2 are not converted; extensions in lower case
  pack.json is optional; when there is one it must be in the pack's own top folder and hold its three options"""
import json
import os
import re
import shutil
import zipfile

from . import hdpack, winpipe
from .errors import Refusal
from .runner import Runner

_STEM = re.compile(r"tex1_([0-9]+)x([0-9]+)_(?:0[xX](?=[0-9a-fA-F]))?([0-9a-fA-F]+)_[0-9]+")
_IMAGES = ("png", "dds", "ktx", "ktx2")
_OPTIONS = ("skip_mipmap", "flip_png_files", "use_new_hash")
_LONGEST_PATH = 240                      # Windows' own limit is 260; the converter adds its own names
FAT32_LIMIT = (4 << 30) - 1


class Pack:
    """What examine() found. `files`: the paths (with '/', from the source's top) the converter can use, in its order."""
    kind = name = source = root = ""
    files = ()
    has_json = False
    ignored = {}
    textures = estimate = unpacked = 0
    odd = False                          # a folder that cannot be given to the converter as it is

    @property
    def needs_bytes(self):
        """Room the conversion takes on the PC."""
        return 0 if self.kind == "hdpk" else self.estimate + self.unpacked


def _long(path):
    path = os.path.abspath(path)
    return path if os.name != "nt" or path.startswith("\\\\") else "\\\\?\\" + path


def _hash_key(key):
    m = re.match(r"\s*(?:0[xX])?([0-9a-fA-F]+)", key)
    return int(m[1], 16) if m and len(m[1]) <= 16 else None


def _read_json(text):
    def bad(en, es):
        return Refusal(f"the pack's pack.json cannot be used: {en}. Ask the pack's author, or download it again.",
                       f"el pack.json del paquete no sirve: {es}. Consulta a quien hizo el paquete, o descárgalo de nuevo.", key="pack-json")
    try:
        data = json.loads(text.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise bad("it is not valid JSON", "no es un JSON válido")
    options = data.get("options") if isinstance(data, dict) else None
    if not isinstance(options, dict):
        raise bad('it has no "options"', 'no tiene "options"')
    for o in _OPTIONS:
        if not isinstance(options.get(o), bool):
            raise bad(f'its option "{o}" is missing or is not true/false', f'su opción "{o}" falta o no es true/false')
    names = {}
    textures = data.get("textures", {})
    if not isinstance(textures, dict):
        raise bad('its "textures" is not a list of names', 'su "textures" no es una lista de nombres')
    for key, value in textures.items():
        h = _hash_key(key)
        for f in ([value] if isinstance(value, str) else value if isinstance(value, list) else []):
            if h is not None and isinstance(f, str):
                names.setdefault(re.split(r"[/\\]", f)[-1], []).append(h)
    return options, names


def _classify(name, skip_mipmap, names):
    """('ok', hashes, (w, h), is colour) or (the reason it is not used, ...)."""
    parts = name.split(".")
    ext = parts[-1]
    if len(parts) < 2 or ext.lower() not in _IMAGES:
        return "other", (), None, True
    m = _STEM.match(name)
    if len(parts) > 3 or not (m or name in names):
        return "name", (), None, True
    if ext not in _IMAGES:
        return "capitals", (), None, True
    if ext in ("ktx", "ktx2"):
        return "ktx", (), None, True
    if ext == "dds" and skip_mipmap:
        return "dds", (), None, True
    hashes = list(names.get(name, ()))
    if m:
        hashes.append(int(m[3], 16) & 0xFFFFFFFFFFFFFFFF)
    return "ok", hashes, (int(m[1]), int(m[2])) if m else None, not (len(parts) == 3 and parts[1] == "norm")


def _converted_bytes(size):
    """What one texture takes once converted: at most twice the game's own size each way (a 4x one is halved), 2048 on its longest
    side, one byte per pixel and its smaller copies."""
    if size is None:
        return 256 * 256 * 4 // 3
    w, h = 2 * size[0], 2 * size[1]
    while max(w, h) > 2048:
        w, h = max(1, w // 2), max(1, h // 2)
    return w * h * 4 // 3


def _find_root(paths):
    """The folder that holds pack.json: the converter reads it only at the top of what it is given."""
    roots = sorted(p[:-len("pack.json")].rstrip("/") for p in paths if p == "pack.json" or p.endswith("/pack.json"))
    if len(roots) > 1 and "" not in roots:
        shown = ", ".join(roots[:4]) + ("..." if len(roots) > 4 else "")
        raise Refusal(f"there is more than one pack in there ({shown}). Choose the folder of only one of them.",
                      f"ahí hay más de un paquete ({shown}). Elige la carpeta de uno solo.", key="pack-several")
    return "" if "" in roots or not roots else roots[0]


def _examine(pack, sizes, read, exclude):
    paths = sorted(sizes)
    pack.root = _find_root(paths)
    top = pack.root + "/" if pack.root else ""
    options, names = {"skip_mipmap": True}, {}
    if top + "pack.json" in sizes:
        options, names = _read_json(read(top + "pack.json"))
        pack.has_json = True
    left_out = {e.lower() for e in exclude}
    ignored, files, best = {}, [], {}
    for p in paths:
        name = p.rsplit("/", 1)[-1]
        if p == top + "pack.json":
            continue
        why, hashes, size, colour = _classify(name, options["skip_mipmap"], names)
        if why == "ok" and not p.startswith(top):
            why = "outside"
        if why != "other" and left_out.intersection(x.lower() for x in p.split("/")[:-1]):
            why = "excluded"
        if why != "ok":
            ignored[why] = ignored.get(why, 0) + 1
            continue
        files.append(p)
        if colour:
            for h in hashes:
                best.setdefault(h, size)
    pack.files, pack.ignored, pack.textures = files, ignored, len(best)
    # (a tenth more: images that are not quite four times the game's stay whole; a real pack of 31 142 took 7 % over the sum)
    pack.estimate = sum(_converted_bytes(s) for s in best.values()) * 11 // 10
    pack.unpacked = sum(sizes[p] for p in files) if pack.kind == "zip" else 0
    if not pack.textures:
        raise _nothing(ignored, paths)
    return pack


def _nothing(ignored, paths):
    inner = [p for p in paths if p.lower().endswith((".zip", ".7z", ".rar"))]
    if inner:
        return Refusal(f"there are no textures there yet: the pack is inside another compressed file ({inner[0]}). Unpack that one and "
                       "choose the folder that comes out.",
                       f"ahí todavía no hay texturas: el paquete está dentro de otro archivo comprimido ({inner[0]}). Descomprímelo y elige "
                       "la carpeta que sale.", key="pack-inner")
    if ignored.get("capitals"):
        return Refusal("the images' names end in capitals (.PNG); they must end in .png.",
                       "los nombres de las imágenes terminan en mayúsculas (.PNG); tienen que terminar en .png.", key="pack-names")
    if ignored.get("dds"):
        return Refusal("the pack only has .dds images and no pack.json that allows them: it is incomplete.",
                       "el paquete sólo tiene imágenes .dds y ningún pack.json que las permita: está incompleto.", key="pack-names")
    if ignored.get("name") or ignored.get("ktx"):
        return Refusal("there are images, but none has the name the game needs (tex1_64x64_0123456789ABCDEF_13.png). It is not a pack for "
                       "Azahar or Citra, or its images were renamed.",
                       "hay imágenes, pero ninguna tiene el nombre que el juego necesita (tex1_64x64_0123456789ABCDEF_13.png). No es un paquete "
                       "para Azahar o Citra, o le cambiaron el nombre a las imágenes.", key="pack-names")
    return Refusal("there are no texture images there.", "ahí no hay imágenes de texturas.", key="pack-empty")


def _hdpk(pack, path):
    with open(path, "rb") as f:
        head = f.read(64)
    size = os.path.getsize(path)
    number = lambda at, n: int.from_bytes(head[at:at + n], "little")
    if len(head) < 64 or head[:8] != b"MH4HDPK1" or number(8, 4) != 1 or number(16, 4) == 0 or number(32, 8) != size:
        raise Refusal("this .hdpk is damaged or incomplete: convert the pack again, or copy the file again.",
                      "este .hdpk está dañado o incompleto: convierte de nuevo el paquete, o copia de nuevo el archivo.", key="hdpk-bad")
    pack.textures, pack.estimate = number(16, 4), size
    return pack


def examine(path, exclude=()):
    """What the player chose, checked by names only; a Refusal (with a key) says in plain words why it cannot be used."""
    exclude = hdpack.check_excludes(list(exclude))
    if not path or not os.path.exists(path):
        raise Refusal(f"the texture pack is not there: {path}", f"el paquete de texturas no está: {path}", key="pack-missing")
    pack = Pack()
    pack.source = os.path.abspath(path)
    base = os.path.basename(pack.source.rstrip("\\/"))
    ext = os.path.splitext(base)[1].lower()
    if os.path.isdir(path):
        pack.kind = "folder"
        sizes, top = {}, _long(path)
        for d, _, files in os.walk(top):
            rel = os.path.relpath(d, top).replace(os.sep, "/")
            for f in files:
                sizes[f if rel == "." else rel + "/" + f] = 0

        def read(p):
            with open(os.path.join(top, *p.split("/")), "rb") as f:
                return f.read()
        _examine(pack, sizes, read, exclude)
        longest = max(len(p) for p in pack.files) + len(pack.source) + 1
        # a .ktx2 wins over the .png of the same texture and then cannot be converted: the converter must not see it
        pack.odd = longest > _LONGEST_PATH or bool(pack.ignored.get("ktx"))
    elif ext == ".hdpk":
        pack.kind = "hdpk"
        _hdpk(pack, path)
    elif ext in (".rar", ".7z"):
        raise Refusal(f"a {ext} file cannot be read here: unpack it first (7-Zip or WinRAR) and choose the folder that comes out.",
                      f"los archivos {ext} no se pueden leer aquí: descomprímelo antes (con 7-Zip o WinRAR) y elige la carpeta que sale.",
                      key="pack-rar")
    elif ext == ".zip":
        pack.kind = "zip"
        try:
            with zipfile.ZipFile(path) as z:
                infos = {i.filename.replace("\\", "/"): i for i in z.infolist() if not i.is_dir()}
                if any(i.flag_bits & 1 for i in infos.values()):
                    raise Refusal("this .zip has a password: unpack it yourself and choose the folder that comes out.",
                                  "este .zip tiene contraseña: descomprímelo tú y elige la carpeta que sale.", key="pack-password")
                _examine(pack, {n: i.file_size for n, i in infos.items()}, lambda p: z.read(infos[p]), exclude)
        except (zipfile.BadZipFile, NotImplementedError, OSError):
            raise Refusal("this .zip is damaged or incomplete: download it again.",
                          "este .zip está dañado o incompleto: descárgalo de nuevo.", key="pack-zip")
    else:
        raise Refusal("that is not a texture pack: choose its folder, its .zip or an already converted .hdpk.",
                      "eso no es un paquete de texturas: elige su carpeta, su .zip o un .hdpk ya convertido.", key="pack-kind")
    raw = os.path.splitext(base)[0] if pack.kind != "folder" else base
    raw = re.sub(r"[^A-Za-z0-9._-]+", "-", raw).strip("-._")
    pack.name = raw or "texturas"
    return pack


def needs_stage(pack):
    return pack.kind == "zip" or pack.odd


def folder_of(pack):
    return os.path.join(pack.source, *pack.root.split("/")) if pack.root else pack.source


def stage(pack, dest, log=lambda t: None):
    """The pack's usable files in `dest`, in short numbered folders that keep their order (of two files for the same texture the
    first one wins). No path of the .zip is ever used: only the files' own names."""
    top = pack.root + "/" if pack.root else ""
    os.makedirs(dest, exist_ok=True)
    z = zipfile.ZipFile(pack.source) if pack.kind == "zip" else None
    try:
        if z:
            infos = {i.filename.replace("\\", "/"): i for i in z.infolist()}
            source = lambda p: z.open(infos[p])
        else:
            source = lambda p: open(os.path.join(_long(pack.source), *p.split("/")), "rb")
        folder, number, total = None, -1, len(pack.files)
        for i, p in enumerate(([top + "pack.json"] if pack.has_json else []) + list(pack.files)):
            where, name = p.rpartition("/")[0], p.rsplit("/", 1)[-1]
            if name == "pack.json" and i == 0 and pack.has_json:
                to = os.path.join(dest, name)
            else:
                if where != folder:
                    folder, number = where, number + 1
                to = os.path.join(dest, f"{number:05d}", name)
                os.makedirs(os.path.dirname(to), exist_ok=True)
            with source(p) as a, open(to, "wb") as b:
                shutil.copyfileobj(a, b, 1 << 20)
            if i % 500 == 0:
                log(f"  unpacked {i}/{total}")
    except (zipfile.BadZipFile, NotImplementedError) as e:
        raise Refusal(f"this .zip is damaged: {e}. Download it again.", "este .zip está dañado: descárgalo de nuevo.", key="pack-zip")
    finally:
        if z:
            z.close()
    return dest


def convert(tool, folder, out, log, runner=None, exclude=()):
    """Runs the converter with the settings of the project's own archive (E145) and logs every line it prints."""
    runner = runner or Runner()
    last = []

    def line(text):
        last.append(text)
        del last[:-6]
        log(text)
    rc, _ = runner.run(list(tool) + [folder, "-o", out] + hdpack.tool_args(exclude), on_line=line)
    if rc != 0 or not os.path.isfile(out):
        why = " / ".join(x for x in last if not x.startswith("hdpack: ")) or f"status {rc}"
        raise Refusal(f"the textures could not be converted: {why}", f"no se pudieron convertir las texturas: {why}", code=1, key="pack-convert")
    return out


def _dir(sd_root):
    return os.path.join(sd_root, "switch", "mh4g", "native", "hdpack")


def installed(sd_root):
    d = _dir(sd_root)
    return sorted(n for n in os.listdir(d) if n.lower().endswith(".hdpk")) if os.path.isdir(d) else []


def check_room_for_another(sd_root, name, replace):
    """The game reads every .hdpk there and the first one wins, so only one may stay; one that is there is the player's."""
    others = [n for n in installed(sd_root) if n.lower() != (name + ".hdpk").lower()]
    if others and not replace:
        raise Refusal(f"there is already another texture pack there ({others[0]}): allow it to be replaced (--replace-textures) or keep it.",
                      f"ya hay otro paquete de texturas ahí ({others[0]}): permite reemplazarlo (--replace-textures) o quédate con ese.",
                      key="pack-there")
    return others


def install(hdpk, sd_root, name, replace, log, fat32=False):
    others = check_room_for_another(sd_root, name, replace)
    if fat32 and os.path.getsize(hdpk) > FAT32_LIMIT:
        raise Refusal("the converted pack is over 4 GB, and a card in FAT32 cannot hold a file that big.",
                      "el paquete convertido pesa más de 4 GB, y una tarjeta en FAT32 no puede guardar un archivo tan grande.", key="pack-fat32")
    to = os.path.join(_dir(sd_root), name + ".hdpk")
    if not winpipe._same(hdpk, to):
        winpipe.copy_verified(hdpk, to, log)
    for n in others:                                              # only once the new one is there and reads back right
        os.remove(os.path.join(_dir(sd_root), n))
        log(f"removed the pack that was there before: {n}")
    return to
