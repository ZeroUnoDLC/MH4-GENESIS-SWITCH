"""The window's texts: both languages complete, with the same blanks to fill, and one for every reason the program can give."""
import inspect
import os
import re
import unittest

from mh4g_build import picker, progress, texts, textures

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.join(os.path.dirname(HERE), "mh4g_build")


class TextsTest(unittest.TestCase):
    def test_both_languages_have_the_same_blanks_and_lines(self):
        for k, (es, en) in texts.T.items():
            self.assertTrue(es.strip() and en.strip(), k)
            self.assertEqual(sorted(re.findall(r"{(\w+)}", es)), sorted(re.findall(r"{(\w+)}", en)), k)
            self.assertEqual(es.count("\n"), en.count("\n"), k)

    def test_every_text_the_window_asks_for_exists(self):
        src = open(os.path.join(CORE, "gui.py"), encoding="utf-8").read()
        asked = set(re.findall(r'\bt\("([a-z_A-Z0-9-]+)"', src))
        self.assertGreater(len(asked), 40)
        self.assertEqual({k for k in asked if not k.endswith("_")} - set(texts.T), set())

    def test_every_problem_of_a_chosen_file_is_explained(self):
        for p in set(re.findall(r'"(usa|other-game|other-version|encrypted|compressed|missing|unknown)"', inspect.getsource(picker))):
            self.assertIn("bad_" + p, texts.T)

    def test_every_stage_and_every_ignored_image_has_words(self):
        for s in progress.STAGES:
            self.assertIn("s_" + s, texts.T)
        for w in ("name", "capitals", "dds", "ktx", "outside", "excluded"):
            self.assertIn(f'"{w}"', inspect.getsource(textures))
            self.assertIn("why_" + w, texts.T)

    def test_every_reason_leads_to_advice(self):
        for k in ("integrity", "pack-rar", "hdpk-bad", "disk-full", "surprise", ""):
            self.assertIn(texts.fix_for(k), texts.T)

    def test_sizes_and_numbers(self):
        self.assertEqual((texts.size(3 << 29, "es"), texts.size(3 << 29, "en"), texts.size(5 << 20, "es")), ("1,5 GB", "1.5 GB", "5 MB"))
        self.assertEqual(texts.number(31142, "en"), "31,142")


if __name__ == "__main__":
    unittest.main()
