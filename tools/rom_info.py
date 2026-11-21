"""Lee sólo las cabeceras de un volcado 3DS e informa Title ID, región, versión y cifrado.

Acepta NCSD (.3ds, .cci), NCCH (.cxi, .app) y CIA (.cia). No modifica el archivo ni copia su
contenido: lee la cabecera NCSD y la de la partición 0, o la cabecera y el TMD de un CIA. Ninguna
está cifrada, ni siquiera en un volcado cifrado. Dekopon sólo ejecuta NCCH descifrados (bit
NoCrypto); los cifrados no aparecen en su biblioteca. Sólo instala CIA con el contenido descifrado.
Formatos: https://www.3dbrew.org/wiki/NCSD, https://www.3dbrew.org/wiki/NCCH,
https://www.3dbrew.org/wiki/CIA y https://www.3dbrew.org/wiki/Title_metadata
"""
import argparse
import json
import struct
from pathlib import Path

NO_CRYPTO = 0x04            # NCCH flags[7]
CONTENT_ENCRYPTED = 0x0001  # TMD content chunk type
CIA_HEADER_SIZE = 0x2020
# Signature type -> size of the signature and its padding (Title_metadata, "Signature Data").
SIGNATURES = {0x10000: 0x23C, 0x10001: 0x13C, 0x10002: 0x7C,
              0x10003: 0x23C, 0x10004: 0x13C, 0x10005: 0x7C}
# Titles of upstream's config/versions.json.
KNOWN_TITLES = {
    0x0004000000126300: ("USA", "base"),
    0x0004000000126100: ("EUR", "base"),
    0x0004000E00126300: ("USA", "update"),
    0x0004000E00126100: ("EUR", "update"),
}


def align64(n: int) -> int:
    return (n + 0x3F) & ~0x3F


def version_string(version: int) -> str:
    return f"v{version >> 10}.{(version >> 4) & 0x3F}.{version & 0xF}"


def describe(program_id: int) -> dict:
    region, kind = KNOWN_TITLES.get(program_id, ("desconocida", "desconocido"))
    return {"program_id": f"{program_id:016X}", "region": region, "kind": kind}


def read_ncch(path: Path, head: bytes, size: int) -> dict:
    with path.open("rb") as f:
        if head[0x100:0x104] == b"NCSD":
            unit = 0x200 << head[0x18E]
            offset_units, size_units = struct.unpack_from("<II", head, 0x120)
            ncch_end = (offset_units + size_units) * unit
            f.seek(offset_units * unit)
            ncch, container = f.read(0x200), "NCSD"
        else:
            ncch, ncch_end, container = head, None, "NCCH"
    if len(ncch) < 0x200 or ncch[0x100:0x104] != b"NCCH":
        raise ValueError(f"{path.name}: la partición 0 no tiene cabecera NCCH")
    return {
        "file": path.name,
        "format": container,
        "size": size,
        **describe(struct.unpack_from("<Q", ncch, 0x118)[0]),
        "product_code": ncch[0x150:0x160].split(b"\0", 1)[0].decode("ascii", "replace"),
        "encrypted": not ncch[0x18F] & NO_CRYPTO,
        "truncated": ncch_end is not None and size < ncch_end,
    }


def read_cia(path: Path, head: bytes, size: int) -> dict:
    header_size, _, _, cert_size, ticket_size, tmd_size = struct.unpack_from("<IHHIII", head, 0)
    content_size = struct.unpack_from("<Q", head, 0x18)[0]
    tmd_offset = align64(align64(align64(header_size) + cert_size) + ticket_size)
    with path.open("rb") as f:
        f.seek(tmd_offset)
        tmd = f.read(tmd_size)
    signature = SIGNATURES.get(struct.unpack_from(">I", tmd, 0)[0]) if len(tmd) >= 4 else None
    if signature is None or len(tmd) < 4 + signature + 0x9C4:
        raise ValueError(f"{path.name}: el TMD del CIA no es legible")
    tmd_head = 4 + signature
    version, count = struct.unpack_from(">HH", tmd, tmd_head + 0x9C)
    if len(tmd) < tmd_head + 0x9C4 + 0x30 * count:
        raise ValueError(f"{path.name}: el TMD declara {count} contenidos y no los contiene")
    types = [struct.unpack_from(">H", tmd, tmd_head + 0x9C4 + 0x30 * i + 6)[0] for i in range(count)]
    return {
        "file": path.name,
        "format": "CIA",
        "size": size,
        **describe(struct.unpack_from(">Q", tmd, tmd_head + 0x4C)[0]),
        "title_version": version,
        "version": version_string(version),
        "contents": count,
        "encrypted": any(kind & CONTENT_ENCRYPTED for kind in types),
        "truncated": size < align64(tmd_offset + tmd_size) + content_size,
    }


def read_info(path: Path) -> dict:
    size = path.stat().st_size
    with path.open("rb") as f:
        head = f.read(0x200)
    if head[0x100:0x104] in (b"NCSD", b"NCCH"):
        return read_ncch(path, head, size)
    if len(head) >= 0x20 and struct.unpack_from("<I", head, 0)[0] == CIA_HEADER_SIZE:
        return read_cia(path, head, size)
    raise ValueError(f"{path.name}: no es un volcado NCSD (.3ds/.cci), NCCH (.cxi/.app) ni CIA")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dump", type=Path, help="volcado propio (.3ds, .cci, .cxi, .app, .cia)")
    args = parser.parse_args()
    print(json.dumps(read_info(args.dump), ensure_ascii=False))


if __name__ == "__main__":
    main()
