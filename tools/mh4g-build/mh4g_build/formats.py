"""What kind of 3DS dump a file is, from its headers only (no keys, no extraction)."""
import os
import struct
from collections import namedtuple

from .errors import Refusal

Info = namedtuple("Info", "kind encrypted")


def sniff(header):
    if len(header) >= 0x104:
        if header[0x100:0x104] == b"NCSD":
            return "ncsd"
        if header[0x100:0x104] == b"NCCH":
            return "ncch"
    if len(header) >= 4 and struct.unpack_from("<I", header, 0)[0] == 0x2020:
        return "cia"
    return "unknown"


def _ncch_encrypted(header):
    # NCCH flags at 0x188..0x18F; flags[7] bit 2 (0x04) is NoCrypto
    if len(header) < 0x190 or header[0x100:0x104] != b"NCCH":
        return None
    return not (header[0x18F] & 0x04)


def inspect_bytes(read_at, size):
    head = read_at(0, 0x200)
    kind = sniff(head)
    if kind == "ncch":
        return Info(kind, _ncch_encrypted(head))
    if kind == "ncsd":
        if len(head) < 0x128:
            return Info(kind, None)
        part0 = struct.unpack_from("<I", head, 0x120)[0] * 0x200
        return Info(kind, _ncch_encrypted(read_at(part0, 0x200)))
    return Info(kind, None)


_HOW = "decrypt it first (this tool never handles keys)"


def check_role(info, role):
    """Notes (warnings) for an acceptable file; a Refusal for an unusable one. `role` is 'base' or 'update'."""
    if info.kind == "unknown":
        raise Refusal(
            "this file is not a 3DS dump the tool reads: it is not a decrypted .3ds/.cci, .cia or .cxi.",
            "este archivo no es un volcado de 3DS que la herramienta lea: no es un .3ds/.cci, .cia o .cxi descifrado.")
    if info.encrypted:
        raise Refusal(
            f"this {info.kind.upper()} dump is encrypted: {_HOW}. Decrypting is out of scope.",
            f"este volcado está cifrado: descífralo primero (la herramienta nunca maneja claves).")
    notes = []
    if role == "update":
        if info.kind == "ncsd":
            raise Refusal(
                "the update must be its .cia (or its installed .app), not a cartridge image (.3ds/.cci).",
                "la actualización tiene que ser su .cia (o su .app instalado), no una imagen de cartucho (.3ds/.cci).")
    elif info.kind == "cia":
        notes.append("the base game as a .cia is untested; if it fails, give the .3ds/.cci or .cxi.")
    return notes


def inspect_path(path, role):
    if os.path.isdir(path):
        raise Refusal(
            f"the {role} is a folder: folders of extracted ExeFS/RomFS files are not accepted, "
            "the runtime needs the RomFS image. Give the decrypted dump file itself.",
            f"el {role} es una carpeta: no se aceptan carpetas de ExeFS/RomFS extraídos, hace falta el archivo del volcado descifrado.")
    if not os.path.isfile(path):
        raise Refusal(f"the {role} file does not exist: {path}", f"el archivo del {role} no existe: {path}")
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        def read_at(off, n):
            f.seek(off)
            return f.read(n)
        info = inspect_bytes(read_at, size)
    return check_role(info, role)
