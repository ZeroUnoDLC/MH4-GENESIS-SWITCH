"""The NRO's hbmenu icon, taken from the player's own game: the large icon of the SMDH in game/icon.bin (48x48, RGB565, in 8x8 tiles
with Morton order inside each tile), upscaled to 256x256 with Lanczos and saved as a baseline JPEG, which elf2nro puts in the NRO.
It is derived from the game: it is made on the player's PC, never shipped, never stored in the repository. Without a usable
icon.bin the generic icon stays, with a note."""
import io
import os
import struct

SMDH_SIZE = 0x36C0
LARGE_ICON_OFFSET = 0x24C0
SIZE = 48
GENERIC = "the generic icon is kept"


def _morton(x, y):
    return (x & 1) | ((y & 1) << 1) | ((x & 2) << 1) | ((y & 2) << 2) | ((x & 4) << 2) | ((y & 4) << 3)


def decode_smdh(smdh):
    """(width, height, RGB bytes) of the large icon. ValueError when it is not an SMDH."""
    if smdh[:4] != b"SMDH" or len(smdh) < SMDH_SIZE:
        raise ValueError("not an SMDH")
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        for x in range(SIZE):
            i = ((y // 8) * (SIZE // 8) + (x // 8)) * 64 + _morton(x % 8, y % 8)
            v = struct.unpack_from("<H", smdh, LARGE_ICON_OFFSET + i * 2)[0]
            r, g, b = (v >> 11) & 0x1F, (v >> 5) & 0x3F, v & 0x1F
            o = (y * SIZE + x) * 3
            out[o], out[o + 1], out[o + 2] = (r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)
    return SIZE, SIZE, bytes(out)


def make_icon_jpeg(smdh):
    from PIL import Image          # Pillow: in the Docker image and in the .exe
    w, h, rgb = decode_smdh(smdh)
    im = Image.frombytes("RGB", (w, h), rgb).resize((256, 256), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=95, progressive=False, optimize=False)
    return buf.getvalue()


def prepare_icon(icon_bin_path, out_jpg, _pillow=True):
    """Writes the JPEG; returns (True, note) or (False, note) when the generic icon stays."""
    try:
        with open(icon_bin_path, "rb") as f:
            smdh = f.read()
    except OSError:
        return False, f"no icon.bin in the game folder: {GENERIC}."
    try:
        decode_smdh(smdh)
    except ValueError:
        return False, f"icon.bin is not an SMDH: {GENERIC}."
    try:
        if not _pillow:
            raise ImportError
        jpg = make_icon_jpeg(smdh)
    except ImportError:
        return False, f"the imaging library is not available: {GENERIC}."
    with open(out_jpg, "wb") as f:
        f.write(jpg)
    return True, "the NRO's icon is the game's own (made on this PC; it is not shared)."
