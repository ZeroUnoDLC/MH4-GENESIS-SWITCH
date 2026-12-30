"""What a chosen file is, told at once from its headers (no keys, no extraction): the base game or the update, which region,
which version. The full check of the contents comes later, when the build starts."""
import os
import struct

from . import formats

REGIONS = {0x00126100: "eur", 0x00126300: "usa"}          # the low half of the title id of Monster Hunter 4 Ultimate
UPDATE_VERSION = 1040                                     # v1.1.0, as the title version of a .cia's TMD
_ARCHIVES = (b"PK\x03\x04", b"7z\xbc\xaf\x27\x1c", b"Rar!\x1a\x07")
_SIGNATURE = {0x00010003: 0x240, 0x00010004: 0x140, 0x00010005: 0x80}      # a TMD's signature type -> where its body starts


def _program(header):
    return struct.unpack_from("<Q", header, 0x118)[0] if len(header) >= 0x190 and header[0x100:0x104] == b"NCCH" else None


def _role_and_region(title):
    role = {0x00040000: "base", 0x0004000E: "update"}.get(title >> 32)
    region = REGIONS.get(title & 0xFFFFFFFF)
    return role, (None if region == "eur" else region or "other-game")


def _cia(read_at):
    head = read_at(0, 0x20)
    if len(head) < 0x20:
        return None, "unknown"
    hs, _, _, cert, tik, tmd, _, _ = struct.unpack("<IHHIIIIQ", head)
    up = lambda n: (n + 63) & ~63
    at = up(hs) + up(cert) + up(tik)
    raw = read_at(at, min(tmd, 0x4000))
    body = _SIGNATURE.get(struct.unpack_from(">I", raw)[0]) if len(raw) >= 4 else None
    chunk = (body or 0) + 0xC4 + 64 * 0x24
    if body is None or len(raw) < chunk + 0x30:
        return None, "unknown"
    title, version = struct.unpack_from(">Q", raw, body + 0x4C)[0], struct.unpack_from(">H", raw, body + 0x9C)[0]
    role, problem = _role_and_region(title)
    if problem:
        return role, problem
    content = read_at(at + up(tmd), 0x200)
    if len(content) < 0x200:
        return role, "unknown"
    if struct.unpack_from(">H", raw, chunk + 6)[0] & 1 or formats._ncch_encrypted(content) is not False:
        return role, "encrypted"
    if role == "update" and version != UPDATE_VERSION:
        return role, "other-version"
    return role, None


def look(path):
    """(role, problem). role: 'base', 'update' or None. problem: None when it is the right file, or one of 'usa', 'other-game',
    'other-version', 'encrypted', 'compressed', 'missing', 'unknown'."""
    if not os.path.isfile(path):
        return None, "missing"
    with open(path, "rb") as f:
        def read_at(off, n):
            f.seek(off)
            return f.read(n)
        head = read_at(0, 0x200)
        if head.startswith(_ARCHIVES):
            return None, "compressed"
        kind = formats.sniff(head)
        if kind == "cia":
            return _cia(read_at)
        if kind == "ncsd" and len(head) >= 0x128:
            head = read_at(struct.unpack_from("<I", head, 0x120)[0] * 0x200, 0x200)
        title = _program(head)
        if title is None:
            return None, "unknown"
        role, problem = _role_and_region(title)
        if problem is None and formats._ncch_encrypted(head):
            problem = "encrypted"
        return role, problem
