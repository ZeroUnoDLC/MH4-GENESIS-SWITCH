import os
import struct
import tempfile
import unittest

from mh4g_build import formats
from mh4g_build.errors import Refusal


def ncch(encrypted=False, at=0):
    """A synthetic NCCH header of 0x200 bytes (magic at +0x100, flags at +0x188)."""
    h = bytearray(0x200)
    h[0x100:0x104] = b"NCCH"
    h[0x188 + 7] = 0 if encrypted else 0x04
    return bytes(h)


def ncsd(encrypted=False, part_units=0x20):
    h = bytearray(0x200)
    h[0x100:0x104] = b"NCSD"
    struct.pack_into("<II", h, 0x120, part_units, 0x1000)
    body = bytearray(part_units * 0x200) + bytearray(ncch(encrypted))
    return bytes(h) + bytes(body[0x200:])  # header, then padding up to the partition, then its NCCH header


def cia():
    return struct.pack("<I", 0x2020) + bytes(0x2000)


def reader(data):
    return (lambda off, n: data[off:off + n]), len(data)


class SniffTest(unittest.TestCase):
    def test_magics(self):
        self.assertEqual(formats.sniff(ncch()), "ncch")
        self.assertEqual(formats.sniff(ncsd()[:0x200]), "ncsd")
        self.assertEqual(formats.sniff(cia()[:0x200]), "cia")
        self.assertEqual(formats.sniff(bytes(0x200)), "unknown")

    def test_short_header_is_unknown(self):
        self.assertEqual(formats.sniff(b"abc"), "unknown")


class InspectTest(unittest.TestCase):
    def test_decrypted_ncsd(self):
        info = formats.inspect_bytes(*reader(ncsd(False)))
        self.assertEqual((info.kind, info.encrypted), ("ncsd", False))

    def test_encrypted_ncsd(self):
        info = formats.inspect_bytes(*reader(ncsd(True)))
        self.assertEqual((info.kind, info.encrypted), ("ncsd", True))

    def test_ncch_flags(self):
        self.assertFalse(formats.inspect_bytes(*reader(ncch(False))).encrypted)
        self.assertTrue(formats.inspect_bytes(*reader(ncch(True))).encrypted)

    def test_cia_encryption_is_left_to_the_extractor(self):
        self.assertIsNone(formats.inspect_bytes(*reader(cia())).encrypted)

    def test_truncated_ncsd_is_unknown_not_a_crash(self):
        data = ncsd()[:0x300]
        self.assertEqual(formats.inspect_bytes(*reader(data)).kind, "ncsd")
        self.assertIsNone(formats.inspect_bytes(*reader(data)).encrypted)


class RoleTest(unittest.TestCase):
    def info(self, data):
        return formats.inspect_bytes(*reader(data))

    def test_base_accepts_ncsd_and_ncch(self):
        self.assertEqual(formats.check_role(self.info(ncsd()), "base"), [])
        self.assertEqual(formats.check_role(self.info(ncch()), "base"), [])

    def test_base_cia_passes_with_a_note(self):
        notes = formats.check_role(self.info(cia()), "base")
        self.assertEqual(len(notes), 1)
        self.assertIn("untested", notes[0])

    def test_update_accepts_cia_and_ncch_but_not_a_cartridge_image(self):
        self.assertEqual(formats.check_role(self.info(cia()), "update"), [])
        self.assertEqual(formats.check_role(self.info(ncch()), "update"), [])
        with self.assertRaises(Refusal) as c:
            formats.check_role(self.info(ncsd()), "update")
        self.assertIn(".cia", c.exception.en)

    def test_encrypted_is_refused_with_the_cause(self):
        with self.assertRaises(Refusal) as c:
            formats.check_role(self.info(ncsd(True)), "base")
        self.assertIn("encrypted", c.exception.en)
        self.assertIn("decrypt", c.exception.en)

    def test_unknown_file_is_refused(self):
        with self.assertRaises(Refusal) as c:
            formats.check_role(self.info(bytes(0x400)), "base")
        self.assertIn("not a", c.exception.en)


class PathTest(unittest.TestCase):
    def test_a_folder_of_extracted_files_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(Refusal) as c:
                formats.inspect_path(d, "base")
            self.assertIn("folder", c.exception.en)

    def test_missing_file_is_refused(self):
        with self.assertRaises(Refusal):
            formats.inspect_path(os.path.join(tempfile.gettempdir(), "no-such-file-mh4g"), "update")

    def test_a_real_synthetic_file_is_read(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.3ds")
            with open(p, "wb") as f:
                f.write(ncsd())
            self.assertEqual(formats.inspect_path(p, "base"), [])
