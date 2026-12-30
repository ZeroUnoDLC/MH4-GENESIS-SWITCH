"""The check made as soon as a file is chosen: what it is, which region and which version, from its headers only."""
import os
import struct
import tempfile
import unittest

from mh4g_build import picker

EUR, USA = 0x0004000000126100, 0x0004000000126300
EUR_UP, USA_UP = 0x0004000E00126100, 0x0004000E00126300


def ncch(program, crypto=False):
    h = bytearray(0x200)
    h[0x100:0x104] = b"NCCH"
    struct.pack_into("<Q", h, 0x118, program)
    h[0x18F] = 0 if crypto else 4
    return bytes(h)


def cartridge(program, crypto=False):
    h = bytearray(0x4000)
    h[0x100:0x104] = b"NCSD"
    struct.pack_into("<II", h, 0x120, 0x20, 0x1000)
    return bytes(h) + ncch(program, crypto)


def cia(title, version, crypto=False, content=None):
    pad = lambda b: b + bytes(-len(b) % 64)
    tmd = bytearray(0x140 + 0xC4 + 64 * 0x24 + 0x30)
    struct.pack_into(">I", tmd, 0, 0x00010004)
    struct.pack_into(">Q", tmd, 0x140 + 0x4C, title)
    struct.pack_into(">HH", tmd, 0x140 + 0x9C, version, 1)
    struct.pack_into(">IHHQ", tmd, 0x140 + 0xC4 + 64 * 0x24, 0, 0, 1 if crypto else 0, 0x200)
    body = content if content is not None else (bytes(range(256)) * 2 if crypto else ncch(title))
    cert, tik = bytes(0xA00), bytes(0x350)
    head = bytearray(0x2020)
    struct.pack_into("<IHHIIIIQ", head, 0, 0x2020, 0, 0, len(cert), len(tik), len(tmd), 0, len(body))
    return pad(bytes(head)) + pad(cert) + pad(tik) + pad(bytes(tmd)) + body


class PickerTest(unittest.TestCase):
    def look(self, data, name="x.bin"):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, name)
            open(p, "wb").write(data)
            return picker.look(p)

    def test_the_two_right_files(self):
        self.assertEqual(self.look(cartridge(EUR)), ("base", None))
        self.assertEqual(self.look(ncch(EUR)), ("base", None))
        self.assertEqual(self.look(cia(EUR_UP, 1040)), ("update", None))

    def test_the_other_region_is_named_at_once(self):
        self.assertEqual(self.look(cartridge(USA)), ("base", "usa"))
        self.assertEqual(self.look(cia(USA_UP, 1072)), ("update", "usa"))

    def test_another_update_of_the_right_region(self):
        self.assertEqual(self.look(cia(EUR_UP, 1024)), ("update", "other-version"))

    def test_encrypted_files(self):
        self.assertEqual(self.look(cartridge(EUR, crypto=True)), ("base", "encrypted"))
        self.assertEqual(self.look(cia(EUR_UP, 1040, crypto=True)), ("update", "encrypted"))
        self.assertEqual(self.look(cia(EUR_UP, 1040, content=ncch(EUR_UP, crypto=True))), ("update", "encrypted"))

    def test_another_game(self):
        self.assertEqual(self.look(cartridge(0x0004000000030800)), ("base", "other-game"))

    def test_a_compressed_file_is_not_a_dump(self):
        for magic in (b"PK\x03\x04", b"7z\xbc\xaf\x27\x1c", b"Rar!\x1a\x07"):
            self.assertEqual(self.look(magic + bytes(0x400)), (None, "compressed"))

    def test_anything_else(self):
        self.assertEqual(self.look(b"hello"), (None, "unknown"))
        self.assertEqual(self.look(b""), (None, "unknown"))

    def test_a_truncated_cia_does_not_crash(self):
        whole = cia(EUR_UP, 1040)
        for n in (0x20, 0x2020, 0x2A00, 0x3000, len(whole) - 0x200):
            role, problem = self.look(whole[:n])
            self.assertIsNotNone(problem)

    def test_a_missing_file_and_a_folder(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(picker.look(os.path.join(d, "none")), (None, "missing"))
            self.assertEqual(picker.look(d), (None, "missing"))
