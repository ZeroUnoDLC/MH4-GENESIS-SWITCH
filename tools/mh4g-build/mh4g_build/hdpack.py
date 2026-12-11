"""The `hdpack` command: a player's Azahar/Citra texture pack turned, on the player's PC, into the one `.hdpk` archive the
console reads (BC7 with mips). The defaults are those of the archive the project's director used (E145): half scale for
images four times the game's texture or more, 2048 as the longest side, every blob verified."""
import os
import re
from collections import namedtuple

from .errors import Refusal

Counts = namedtuple("Counts", "png dds ktx2")


def safe_name(name_or_none, pack_folder_name):
    raw = name_or_none if name_or_none is not None else pack_folder_name
    if name_or_none is not None and (any(c in raw for c in "/\\") or raw.strip() in ("", ".", "..") or ".." in raw):
        raise Refusal(f"the archive name '{raw}' is not a plain file name.",
                      f"el nombre '{raw}' del archivo no es un nombre de archivo simple.")
    if name_or_none is None:
        raw = re.sub(r"[^A-Za-z0-9._-]+", "-", raw).strip("-._")
    raw = re.sub(r"\.hdpk$", "", raw, flags=re.I)
    if not re.fullmatch(r"[A-Za-z0-9._-]+", raw):
        raise Refusal("the archive name may only hold letters, digits, dots, dashes and underscores (give one with --name).",
                      "el nombre sólo puede llevar letras, dígitos, puntos, guiones y guiones bajos (usa --name).")
    return raw


def check_excludes(names):
    for n in names:
        if not n.strip() or "/" in n or "\\" in n:
            raise Refusal(f"--exclude-dir takes a folder NAME (not a path, not empty): '{n}'.",
                          f"--exclude-dir lleva el NOMBRE de una carpeta (no una ruta, no vacío): '{n}'.")
    return list(names)


def scan_pack(path):
    if not os.path.exists(path):
        raise Refusal(f"the texture pack folder does not exist: {path}", f"no existe la carpeta del paquete: {path}")
    if not os.path.isdir(path):
        raise Refusal("the texture pack must be a folder (unzip it first), not a file.",
                      "el paquete tiene que ser una carpeta (descomprímelo antes), no un archivo.")
    png = dds = ktx2 = 0
    for _, _, files in os.walk(path):
        for f in files:
            ext = os.path.splitext(f)[1].lower()
            png += ext == ".png"
            dds += ext == ".dds"
            ktx2 += ext == ".ktx2"
    if png + dds + ktx2 == 0:
        raise Refusal("no texture images (.png, .dds, .ktx2) were found in that folder. Give the folder of an Azahar or Citra "
                      "pack, the one that holds the tex1_... files (possibly in sub-folders).",
                      "no hay imágenes de texturas (.png, .dds, .ktx2) en esa carpeta. Da la carpeta de un paquete de Azahar "
                      "o Citra, la que tiene los archivos tex1_... (quizá en subcarpetas).")
    return Counts(png, dds, ktx2)


def tool_args(excludes):
    args = ["--scale", "half", "--max-size", "2048", "--verify"]
    for e in excludes:
        args += ["--exclude-dir", e]
    return args
