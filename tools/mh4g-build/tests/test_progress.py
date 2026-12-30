"""The progress the window shows, worked out from the lines the build already prints."""
import unittest

from mh4g_build import progress


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def tracker(**kw):
    c = Clock()
    return progress.Tracker(clock=c, **dict(dict(game=True, textures=False, jobs=8), **kw)), c


class StagesTest(unittest.TestCase):
    def test_the_stages_depend_on_what_was_asked(self):
        self.assertEqual(tracker()[0].stages, ["check", "data", "translate", "compile", "link", "copy"])
        self.assertEqual(tracker(textures=True)[0].stages, ["check", "data", "translate", "compile", "link", "copy", "textures"])
        self.assertEqual(tracker(game=False, textures=True)[0].stages, ["textures"])

    def test_the_builds_own_step_lines_move_it(self):
        t, _ = tracker(textures=True)
        seen = []
        for line in ("== inputs (hashes and sizes only)", "== version", "== the game folder (prepare_game)",
                     "== the game's C (translator + patch 0004)", "== the PICA programs",
                     "== the game's code for the console (8 jobs; 15.7 GB of memory seen)", "== the NRO", "== writing the result",
                     "== the HD textures"):
            t.feed(line)
            seen.append(t.stage)
        self.assertEqual(seen, ["check", "check", "data", "translate", "translate", "compile", "link", "copy", "textures"])

    def test_every_step_the_build_names_is_known(self):
        import inspect
        import re
        from mh4g_build import winbuild
        names = re.findall(r'self\.step\(f?"([^"]+)"', inspect.getsource(winbuild.Build))
        self.assertGreaterEqual(len(names), 7)
        for n in names:
            self.assertIsNotNone(progress.stage_of("== " + n), n)

    def test_done_stages(self):
        t, _ = tracker()
        t.feed("== the NRO")
        self.assertEqual(t.done(), ["check", "data", "translate", "compile"])


class FractionTest(unittest.TestCase):
    def test_it_never_goes_back_and_ends_at_one(self):
        t, c = tracker()
        last = 0.0
        lines = ["== inputs"] + ["== the game's C"] + [f"  analysed {n}/40000" for n in range(2000, 42000, 2000)] + \
                ["== the game's code for the console (8 jobs)"] + [f"  compiled {n}/210 ({n} s)" for n in range(20, 211, 20)] + \
                ["== the NRO", "== writing the result", "  copied romfs.bin 100/2592 MB", "  copied romfs.bin 2592/2592 MB"]
        for line in lines:
            c.t += 7
            t.feed(line)
            self.assertGreaterEqual(t.fraction(), last)
            self.assertLess(t.fraction(), 1.0)
            last = t.fraction()
        t.finish()
        self.assertEqual(t.fraction(), 1.0)

    def test_time_passing_with_no_lines_moves_it_a_little(self):
        t, c = tracker()
        t.feed("== the game's C")
        a = t.fraction()
        c.t += 30
        self.assertGreater(t.fraction(), a)

    def test_a_compile_that_is_half_done_leaves_about_as_much_as_it_took(self):
        t, c = tracker()
        t.feed("== the game's code for the console (8 jobs)")
        c.t = 400
        t.feed("  compiled 105/210 (400 s)")
        left = t.seconds_left()
        self.assertGreater(left, 400)
        self.assertLess(left, 700)

    def test_a_slow_pc_makes_what_is_left_longer(self):
        fast, cf = tracker()
        slow, cs = tracker()
        for t, c, k in ((fast, cf, 150), (slow, cs, 600)):
            t.feed("== the game's C")
            c.t += k
            t.feed("== the game's code for the console (8 jobs)")
        self.assertGreater(slow.seconds_left(), 2 * fast.seconds_left())

    def test_the_textures_use_the_converters_own_estimate(self):
        t, c = tracker(game=False, textures=True)
        t.feed("== the HD textures")
        c.t = 10
        t.feed("hdpack: 100/1000 textures (10.0%), 5.0 MiB written, 0 failed, 10 s, about 90 s left")
        self.assertTrue(85 <= t.seconds_left() <= 200)


class WordsTest(unittest.TestCase):
    def test_the_time_left_is_said_in_round_words(self):
        for s, es, en in ((20, "menos de un minuto", "less than a minute"), (70, "alrededor de 1 minuto", "about 1 minute"),
                          (400, "unos 7 minutos", "about 7 minutes"), (1500, "unos 25 minutos", "about 25 minutes"),
                          (4000, "más de una hora", "more than an hour")):
            self.assertEqual((progress.words(s, "es"), progress.words(s, "en")), (es, en))
