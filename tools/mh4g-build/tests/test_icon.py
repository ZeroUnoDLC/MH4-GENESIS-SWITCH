import io
import os
import struct
import tempfile
import unittest

from mh4g_build import icon

try:
    from PIL import Image
except ImportError:  # the Docker image and the .exe carry Pillow; a bare Python may not
    Image = None


def morton_index(x, y):
    """Position of the pixel (x, y), 0..7, inside an 8x8 tile in Morton (Z-order): bits of x and y interleaved, x first."""
    i = 0
    for b in range(3):
        i |= ((x >> b) & 1) << (2 * b)
        i |= ((y >> b) & 1) << (2 * b + 1)
    return i


def rgb565(r, g, b):
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def synthetic_smdh(pixel):
    """A 0x36C0-byte SMDH whose large icon is pixel(x, y) -> (r, g, b), written the way the 3DS stores it."""
    data = bytearray(0x36C0)
    data[:4] = b"SMDH"
    for y in range(48):
        for x in range(48):
            tile = (y // 8) * 6 + (x // 8)
            idx = tile * 64 + morton_index(x % 8, y % 8)
            struct.pack_into("<H", data, 0x24C0 + idx * 2, rgb565(*pixel(x, y)))
    return bytes(data)


def pattern(x, y):
    return ((x * 5) % 256 & 0xF8, (y * 5) % 256 & 0xFC, ((x + y) * 3) % 256 & 0xF8)


class DecodeTest(unittest.TestCase):
    def test_every_pixel_lands_where_the_morton_order_says(self):
        w, h, rgb = icon.decode_smdh(synthetic_smdh(pattern))
        self.assertEqual((w, h, len(rgb)), (48, 48, 48 * 48 * 3))
        for (x, y) in ((0, 0), (1, 0), (0, 1), (7, 7), (8, 0), (0, 8), (47, 47), (13, 29), (30, 5)):
            r, g, b = pattern(x, y)
            got = tuple(rgb[(y * 48 + x) * 3:(y * 48 + x) * 3 + 3])
            self.assertEqual(got, (r | (r >> 5), g | (g >> 6), b | (b >> 5)), (x, y))

    def test_a_solid_colour_is_expanded_to_the_full_range(self):
        _, _, rgb = icon.decode_smdh(synthetic_smdh(lambda x, y: (0xF8, 0xFC, 0xF8)))
        self.assertEqual(set(rgb), {255})
        _, _, rgb = icon.decode_smdh(synthetic_smdh(lambda x, y: (0, 0, 0)))
        self.assertEqual(set(rgb), {0})

    def test_not_an_smdh_or_too_short_is_refused(self):
        with self.assertRaises(ValueError):
            icon.decode_smdh(b"XXXX" + bytes(0x36C0))
        with self.assertRaises(ValueError):
            icon.decode_smdh(b"SMDH" + bytes(100))


@unittest.skipIf(Image is None, "Pillow not installed")
class JpegTest(unittest.TestCase):
    def test_a_baseline_256_square_jpeg_comes_out(self):
        jpg = icon.make_icon_jpeg(synthetic_smdh(pattern))
        im = Image.open(io.BytesIO(jpg))
        self.assertEqual((im.format, im.size, im.mode), ("JPEG", (256, 256), "RGB"))
        self.assertFalse(im.info.get("progressive") or im.info.get("progression"))
        self.assertLess(len(jpg), 0x10000)

    def test_the_same_input_gives_the_same_bytes(self):
        s = synthetic_smdh(pattern)
        self.assertEqual(icon.make_icon_jpeg(s), icon.make_icon_jpeg(s))


@unittest.skipIf(Image is None, "Pillow not installed")
class PrepareTest(unittest.TestCase):
    def test_a_good_icon_bin_writes_the_jpeg_and_says_so(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, "icon.bin"), os.path.join(d, "i.jpg")
            open(src, "wb").write(synthetic_smdh(pattern))
            ok, note = icon.prepare_icon(src, out)
            self.assertTrue(ok)
            self.assertTrue(os.path.getsize(out) > 0)

    def test_a_missing_file_keeps_the_generic_icon_with_a_note(self):
        with tempfile.TemporaryDirectory() as d:
            ok, note = icon.prepare_icon(os.path.join(d, "none.bin"), os.path.join(d, "i.jpg"))
            self.assertFalse(ok)
            self.assertIn("generic", note)
            self.assertFalse(os.path.exists(os.path.join(d, "i.jpg")))

    def test_not_an_smdh_keeps_the_generic_icon_with_a_note(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "icon.bin")
            open(src, "wb").write(b"not an smdh" * 2000)
            ok, note = icon.prepare_icon(src, os.path.join(d, "i.jpg"))
            self.assertFalse(ok)
            self.assertIn("generic", note)


class NoPillowTest(unittest.TestCase):
    def test_without_pillow_the_generic_icon_is_kept_with_a_note(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "icon.bin")
            open(src, "wb").write(synthetic_smdh(pattern))
            ok, note = icon.prepare_icon(src, os.path.join(d, "i.jpg"), _pillow=False)
            self.assertFalse(ok)
            self.assertIn("generic", note)
