"""Lee sólo la cabecera de un volcado 3DS e informa Title ID, región, código de producto y cifrado.

Acepta NCSD (.3ds, .cci) y NCCH (.cxi, .app). No modifica el archivo ni copia su contenido: lee la
cabecera NCSD y la cabecera de la partición 0, que no están cifradas ni siquiera en un volcado
cifrado. Dekopon sólo ejecuta volcados descifrados (bit NoCrypto); los cifrados no aparecen en su
biblioteca. Formato de las cabeceras: https://www.3dbrew.org/wiki/NCSD y https://www.3dbrew.org/wiki/NCCH
"""
import argparse
import json
import struct
from pathlib import Path

NO_CRYPTO = 0x04   # NCCH flags[7]
KNOWN_TITLES = {0x0004000000126300: "USA", 0x0004000000126100: "EUR"}   # upstream config/versions.json


def read_info(path: Path) -> dict:
    size = path.stat().st_size
    with path.open("rb") as f:
        head = f.read(0x200)
        if head[0x100:0x104] == b"NCSD":
            unit = 0x200 << head[0x18E]
            offset_units, size_units = struct.unpack_from("<II", head, 0x120)
            ncch_offset, ncch_end = offset_units * unit, (offset_units + size_units) * unit
            f.seek(ncch_offset)
            ncch = f.read(0x200)
            container = "NCSD"
        elif head[0x100:0x104] == b"NCCH":
            ncch, ncch_end, container = head, None, "NCCH"
        else:
            raise ValueError(f"{path.name}: no es un volcado NCSD (.3ds/.cci) ni NCCH (.cxi/.app)")
    if len(ncch) < 0x200 or ncch[0x100:0x104] != b"NCCH":
        raise ValueError(f"{path.name}: la partición 0 no tiene cabecera NCCH")
    program_id = struct.unpack_from("<Q", ncch, 0x118)[0]
    return {
        "file": path.name,
        "format": container,
        "size": size,
        "program_id": f"{program_id:016X}",
        "region": KNOWN_TITLES.get(program_id, "desconocida"),
        "product_code": ncch[0x150:0x160].split(b"\0", 1)[0].decode("ascii", "replace"),
        "encrypted": not ncch[0x18F] & NO_CRYPTO,
        "truncated": ncch_end is not None and size < ncch_end,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dump", type=Path, help="volcado propio (.3ds, .cci, .cxi, .app)")
    args = parser.parse_args()
    print(json.dumps(read_info(args.dump), ensure_ascii=False))


if __name__ == "__main__":
    main()
