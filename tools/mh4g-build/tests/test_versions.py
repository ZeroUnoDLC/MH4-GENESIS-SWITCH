import unittest

from mh4g_build import versions
from mh4g_build.errors import Refusal

# the public hashes of config/versions.json (not game data); FAKE is a made-up pair
EUR_CODE = "0a927cb1a59d90c8c806fed091b3755cd518b3f8"
EUR_SCI = "4b616a9ab78781213c1bffa1840d623f7d5cfe7d"
USA_CODE = "c9225f87ca3f65e8537484d029b08b8b04c3717d"
USA_SCI = "df862f7556cd8ec22496512a358bd639a98e3cdd"
EUR_BASE_CODE = "af19fba3a7e5150b55edfd2e2675dc24bfcabc06"
EUR_BASE_SCI = "ac9ab031eddf01007f4502fa5bda92caba8fa5c7"
USA_BASE_CODE = "6fac6b17f64e453a1c70b5727787fd1618119917"
USA_BASE_SCI = "58a5f5e1f9ff58a4339d0ea74fa9e8838f7720ba"
FAKE = "f" * 40


class IdentifyTest(unittest.TestCase):
    def test_the_four_known_versions_are_recognised_by_name(self):
        self.assertEqual(versions.identify(EUR_CODE, EUR_SCI).key, "eur_v110")
        self.assertEqual(versions.identify(USA_CODE, USA_SCI).key, "usa_v130")
        self.assertEqual(versions.identify(EUR_BASE_CODE, EUR_BASE_SCI).key, "eur_v100")
        self.assertEqual(versions.identify(USA_BASE_CODE, USA_BASE_SCI).key, "usa_v010")

    def test_unknown_code_is_none(self):
        self.assertIsNone(versions.identify(FAKE, EUR_SCI))

    def test_hashes_compare_case_insensitively(self):
        self.assertEqual(versions.identify(EUR_CODE.upper(), EUR_SCI.upper()).key, "eur_v110")


class RequireEurTest(unittest.TestCase):
    def test_eur_v110_passes(self):
        self.assertEqual(versions.require_eur110(EUR_CODE, EUR_SCI).key, "eur_v110")

    def test_usa_is_refused_with_its_name(self):
        with self.assertRaises(Refusal) as c:
            versions.require_eur110(USA_CODE, USA_SCI)
        self.assertIn("USA v1.3.0", c.exception.en)
        self.assertIn("EUR v1.1.0", c.exception.en)
        self.assertEqual(c.exception.code, 2)

    def test_base_without_the_update_is_refused_and_says_so(self):
        with self.assertRaises(Refusal) as c:
            versions.require_eur110(EUR_BASE_CODE, EUR_BASE_SCI)
        self.assertIn("update", c.exception.en)
        self.assertIn("v1.0.0", c.exception.en)

    def test_unknown_version_is_refused_with_both_hashes_and_no_region_guess(self):
        with self.assertRaises(Refusal) as c:
            versions.require_eur110(FAKE, FAKE)
        self.assertIn("unknown", c.exception.en.lower())
        self.assertIn(FAKE, c.exception.en)

    def test_known_code_with_a_different_exheader_is_refused(self):
        with self.assertRaises(Refusal) as c:
            versions.require_eur110(EUR_CODE, FAKE)
        self.assertIn("exheader", c.exception.en)
