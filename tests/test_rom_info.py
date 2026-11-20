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


def test_rejects_other_files(tmp_path):
    path = tmp_path / "notes.3ds"
    path.write_bytes(bytes(0x400))
    with pytest.raises(ValueError):
        read_info(path)
