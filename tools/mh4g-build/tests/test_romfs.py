import unittest

from mh4g_build import romfs
from mh4g_build.errors import Refusal

BASE_SHA = "67f0bf077301d4445da0a4f805964fdc4c55b485d1414a643eedfc6de21688ef"
UPD_SHA = "d6fd78d598e7296e5b2827a2891b092f9d41cbc0a1c1281427c49ef95a289c0b"
FAKE = "e" * 64


class RomfsTest(unittest.TestCase):
    def test_known_pair_is_accepted_without_warnings(self):
        self.assertEqual(romfs.decide("romfs.bin", 2718121984, BASE_SHA, False), [])
        self.assertEqual(romfs.decide("update_romfs.bin", 34476032, UPD_SHA, False), [])

    def test_different_hash_is_refused_by_default(self):
        with self.assertRaises(Refusal) as c:
            romfs.decide("romfs.bin", 2718121984, FAKE, False)
        self.assertIn("--allow-unknown-romfs", c.exception.en)
        self.assertIn(FAKE, c.exception.en)

    def test_the_flag_lets_it_pass_with_a_loud_warning(self):
        w = romfs.decide("update_romfs.bin", 1, FAKE, True)
        self.assertEqual(len(w), 1)
        self.assertIn("UNTESTED", w[0])

    def test_the_flag_does_not_excuse_a_known_hash_in_the_wrong_slot(self):
        with self.assertRaises(Refusal):
            romfs.decide("romfs.bin", 34476032, UPD_SHA, True)

    def test_unknown_slot_is_a_programming_error(self):
        with self.assertRaises(ValueError):
            romfs.decide("code.bin", 1, FAKE, False)
