"""tools/rom_info.py on synthetic headers: no game data."""
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from rom_info import read_info  # noqa: E402

USA = 0x0004000000126300


def ncch_header(program_id: int, product: bytes, flags7: int) -> bytes:
    header = bytearray(0x200)
    header[0x100:0x104] = b"NCCH"
    struct.pack_into("<Q", header, 0x118, program_id)
    header[0x150:0x150 + len(product)] = product
    header[0x18F] = flags7
    return bytes(header)


def write_cci(path: Path, flags7: int, partition_units: int = 0x10, keep: int | None = None) -> Path:
    """NCSD image whose partition 0 starts at media unit 0x20 (0x4000) and spans `partition_units`."""
    ncsd = bytearray(0x200)
    ncsd[0x100:0x104] = b"NCSD"
    struct.pack_into("<II", ncsd, 0x120, 0x20, partition_units)
    image = bytes(ncsd) + bytes(0x4000 - 0x200) + ncch_header(USA, b"CTR-P-BFGE", flags7)
    image += bytes(0x4000 + partition_units * 0x200 - len(image))
    path.write_bytes(image[:keep] if keep is not None else image)
    return path


def test_decrypted_cci(tmp_path):
    info = read_info(write_cci(tmp_path / "game.3ds", flags7=0x04))
    assert info["format"] == "NCSD"
    assert info["program_id"] == "0004000000126300"
    assert info["region"] == "USA"
    assert info["product_code"] == "CTR-P-BFGE"
    assert info["kind"] == "base"
    assert info["encrypted"] is False
    assert info["truncated"] is False


def test_encrypted_cci(tmp_path):
    info = read_info(write_cci(tmp_path / "game.3ds", flags7=0x00))
    assert info["encrypted"] is True


def test_truncated_cci(tmp_path):
    info = read_info(write_cci(tmp_path / "game.3ds", flags7=0x04, keep=0x4000 + 0x400))
    assert info["truncated"] is True


def test_bare_ncch(tmp_path):
    path = tmp_path / "game.cxi"
    path.write_bytes(ncch_header(0x0004000000126100, b"CTR-P-BFGP", 0x04))
    info = read_info(path)
    assert info["format"] == "NCCH"
    assert info["region"] == "EUR"
    assert info["encrypted"] is False


def align(n: int) -> int:
    return (n + 0x3F) & ~0x3F


def write_cia(path: Path, title_id: int, version: int, content_types: list[int]) -> Path:
    """CIA with an RSA-2048 TMD (signature type 0x00010004) and empty contents."""
    tmd = bytearray(4 + 0x100 + 0x3C + 0x9C4 + 0x30 * len(content_types))
    struct.pack_into(">I", tmd, 0, 0x00010004)
    head = 4 + 0x100 + 0x3C
    struct.pack_into(">Q", tmd, head + 0x4C, title_id)
    struct.pack_into(">HH", tmd, head + 0x9C, version, len(content_types))
    for i, kind in enumerate(content_types):
        struct.pack_into(">IHHQ", tmd, head + 0x9C4 + 0x30 * i, i, i, kind, 0x10)
    cert, ticket = bytes(0xA00), bytes(0x350)
    header = bytearray(0x2020)
    struct.pack_into("<IHHIIIIQ", header, 0, 0x2020, 0, 0, len(cert), len(ticket), len(tmd), 0,
                     0x10 * len(content_types))
    image = bytearray()
    for part in (header, cert, ticket, tmd):
        image += part
        image += bytes(align(len(image)) - len(image))
    image += bytes(0x10 * len(content_types))
    path.write_bytes(bytes(image))
    return path


def test_decrypted_update_cia(tmp_path):
    info = read_info(write_cia(tmp_path / "update.cia", 0x0004000E00126100, 1040, [0x0000, 0x4000]))
    assert info["format"] == "CIA"
    assert info["program_id"] == "0004000E00126100"
    assert info["region"] == "EUR"
    assert info["kind"] == "update"
    assert info["title_version"] == 1040
    assert info["version"] == "v1.1.0"
    assert info["contents"] == 2
    assert info["encrypted"] is False


def test_encrypted_cia(tmp_path):
    info = read_info(write_cia(tmp_path / "update.cia", 0x0004000E00126300, 1072, [0x0001]))
    assert info["region"] == "USA"
    assert info["version"] == "v1.3.0"
    assert info["encrypted"] is True


def test_rejects_other_files(tmp_path):
    path = tmp_path / "notes.3ds"
    path.write_bytes(bytes(0x400))
    with pytest.raises(ValueError):
        read_info(path)
