"""The guided window, driven with no screen: what it accepts, what it says, and that every page draws in both languages."""
import argparse
import os
import tempfile
import time
import unittest

from mh4g_build.errors import Refusal
from tests import test_picker, test_textures

try:                                                              # the Docker image has no tkinter, and no screen to draw on
    import tkinter as tk
    tk.Tk().destroy()
except Exception as e:
    raise unittest.SkipTest(f"no window here: {e}")
from mh4g_build import gui  # noqa: E402


def args(**kw):
    d = dict(base=None, update=None, out=None, sd=None, jobs=4, allow_unknown_romfs=False, work=None, keep_work=False, dry_run=False,
             payload=None, selftest_gui=False, textures=None, textures_only=False, replace_textures=False, exclude_dir=[], lang="es")
    d.update(kw)
    return argparse.Namespace(**d)


def words(w):
    """Every text under a widget."""
    out = []
    for c in w.winfo_children():
        try:
            out.append(str(c.cget("text")))
        except tk.TclError:
            pass
        out += words(c)
    return out


class WindowTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = d.name
        self.base = self.file("a.3ds", test_picker.cartridge(test_picker.EUR))
        self.update = self.file("b.cia", test_picker.cia(test_picker.EUR_UP, 1040))

    def file(self, name, data):
        p = os.path.join(self.d, name)
        with open(p, "wb") as f:
            f.write(data)
        return p

    def app(self, run=lambda a, log, refused, runner: 0, **kw):
        app = gui.App(args(**kw), run, self.d, visible=False)
        self.addCleanup(app.root.destroy)
        return app

    def until(self, app, done, seconds=8):
        end = time.time() + seconds
        while not done() and time.time() < end:
            app.root.update()
            time.sleep(0.02)
        self.assertTrue(done())

    def forward(self, app):
        """The state of the button that goes on."""
        inner = app.foot.winfo_children()[0]
        last = [b for b in inner.winfo_children() if b.winfo_class() == "TButton" and str(b.cget("style")) == "Primary.TButton"][-1]
        return not last.instate(["disabled"])

    def test_the_credits_are_on_the_first_page_from_the_start(self):
        for lang in ("es", "en"):
            text = " ".join(words(self.app(lang=lang).body))
            for name in ("4u-native", "khorne-hub", "MH4UltimateDC", "CompaLarios18", "NXVK", "devkitA64"):
                self.assertIn(name, text)
            self.assertIn("modific" if lang == "es" else "modified", text)

    def test_files_chosen_the_wrong_way_round_are_put_in_place(self):
        app = self.app()
        app.show("files")
        self.assertFalse(self.forward(app))
        app.take_file("base", self.update)
        self.assertEqual((app.files["update"], app.files["base"]), (self.update, ""))
        app.take_file("update", self.base)
        self.assertEqual((app.files["base"], app.checks), (self.base, {"base": "ok", "update": "ok"}))
        self.assertTrue(self.forward(app))

    def test_the_wrong_region_is_explained_and_stops_there(self):
        app = self.app(update=self.update)
        app.show("files")
        app.take_file("base", self.file("usa.3ds", test_picker.cartridge(test_picker.USA)))
        self.assertIn("norteamericana", " ".join(words(app.body)))
        self.assertFalse(self.forward(app))

    def test_no_textures_is_the_first_answer_and_a_pack_is_checked(self):
        app = self.app()
        app.show("textures")
        self.assertFalse(app.tex_on)
        self.assertTrue(self.forward(app))
        app.set(tex_on=True)
        self.assertFalse(self.forward(app))
        self.assertIn("tex1_64x64", " ".join(words(app.body)))
        test_textures.tree(os.path.join(self.d, "p"), {test_textures.A: b"1", "x/espada.png": b""})
        app.take_pack(os.path.join(self.d, "p"))
        self.until(app, lambda: app.pack)
        self.assertTrue(self.forward(app))
        app.take_pack(self.file("p.rar", b"x"))
        self.until(app, lambda: app.pack_no)
        self.assertFalse(self.forward(app))
        self.assertIn("7-Zip", " ".join(words(app.body)))

    def test_every_page_draws_in_both_languages(self):
        app = self.app(base=self.base, update=self.update, out=self.d)
        for mode in ("game", "textures"):
            app.mode, app.tex_on = mode, True
            app.take_pack(self.file("mio.hdpk", test_textures.hdpk(5)))
            self.until(app, lambda: app.pack)
            for page in gui.PAGES[mode][:-1]:
                for lang in ("es", "en"):
                    app.lang = lang
                    app.show(page)
                    self.assertGreater(len(words(app.body)), 3)

    def test_the_answers_reach_the_build_and_the_end_says_what_to_do(self):
        got = []

        def run(a, log, refused, runner):
            got.append(a)
            log("== inputs (hashes and sizes only)")
            print("printed by a tool")
            return 0
        app = self.app(run, base=self.base, update=self.update, out=self.d)
        app.begin()
        self.until(app, lambda: app.result is not None)
        self.assertEqual((got[0].base, got[0].update, got[0].out, got[0].sd, got[0].textures), (self.base, self.update, self.d, None, None))
        self.assertIn("printed by a tool", app.log)
        text = " ".join(words(app.body))
        self.assertIn("mantén apretado el botón R", text)
        self.assertIn("No compartas nunca", text)

    def test_a_refusal_is_shown_in_the_players_language_with_advice(self):
        def run(a, log, refused, runner):
            refused(Refusal("damaged copy", "copia dañada", key="integrity"))
            return 2
        app = self.app(run, base=self.base, update=self.update, out=self.d)
        app.begin()
        self.until(app, lambda: app.result == 2)
        text = " ".join(words(app.body))
        self.assertIn("Copia dañada.", text)
        self.assertIn("Vuelve a sacarlo", text)

    def test_the_details_to_share_do_not_name_the_windows_user(self):
        text = gui.shareable([r"input base: C:\Users\Ana Paz\a.3ds", "gcc C:/Users/ana paz/AppData/x.c"], r"C:\Users\Ana Paz")
        self.assertNotIn("paz", text.lower())
        self.assertIn(r"~\a.3ds", text)

    def test_stop_ends_a_tool_that_prints_nothing(self):
        def run(a, log, refused, runner):
            log("== the game's C")
            while True:
                pass
        app = self.app(run, base=self.base, update=self.update, out=self.d)
        app.begin()
        self.until(app, lambda: app.log)
        app.stop()
        self.until(app, lambda: app.result == "stopped")
        self.assertIn("Detuviste", " ".join(words(app.body)))


if __name__ == "__main__":
    unittest.main()
