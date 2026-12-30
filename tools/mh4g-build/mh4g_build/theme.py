"""The look of the window: the project's colours, the channel's logo and the few images ttk needs (drawn here, at the screen's own
scale, so nothing but the logo is a file)."""
import io
import os
import sys
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageDraw

NIGHT, INK, SOFT, LINE, FIELD, PAPER = "#131a30", "#1b2442", "#4d5674", "#c9cfe0", "#eef1f9", "#ffffff"
CORAL, CORAL_HOT, CORAL_DEEP, GOOD, BAD, WARN = "#ff7a59", "#ff9175", "#a8321a", "#1c7f50", "#bf2f1b", "#9a6512"
PALE, FAINT = "#dfe3f2", "#8f99b9"


def logo_path():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "assets", "zero-logo.png")


def logo(side):
    """The logo without its empty margins, in a square of `side` pixels, over nothing."""
    im = Image.open(logo_path()).convert("RGBA")
    im = im.crop(im.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox())
    im.thumbnail((side, side), Image.LANCZOS)
    out = Image.new("RGBA", (side, side))
    out.alpha_composite(im, ((side - im.width) // 2, (side - im.height) // 2))
    return out


def badge(side):
    """The program's icon: the logo over the night blue it is easiest to see on, with round corners."""
    big = max(side * 4, 256)
    im = Image.new("RGBA", (big, big))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, big - 1, big - 1), big * 0.2, fill=NIGHT)
    mark = logo(round(big * 0.88))
    im.alpha_composite(mark, ((big - mark.width) // 2, (big - mark.height) // 2))
    return im.resize((side, side), Image.LANCZOS)


def write_ico(path):
    sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
    images = [badge(s) for s in sizes]
    images[-1].save(path, format="ICO", sizes=[(s, s) for s in sizes], append_images=images[:-1])


def write_installer_art(folder):
    """The installer's two images: the tall one of its first and last pages, and the small one of the others."""
    for w, h in ((202, 386), (336, 643), (534, 1022)):
        im = Image.new("RGBA", (w, h), NIGHT)
        mark = logo(round(w * 0.86))
        im.alpha_composite(mark, ((w - mark.width) // 2, round(h * 0.34) - mark.height // 2))
        im.convert("RGB").save(os.path.join(folder, f"side-{w}.png"))
    for s in (58, 97, 159):
        badge(s).save(os.path.join(folder, f"small-{s}.png"))


class Theme:
    def __init__(self, root):
        self.root, self.scale, self._keep = root, max(1.0, root.winfo_fpixels("1i") / 96), {}
        self.body, self.small, self.bold = ("Segoe UI", 10), ("Segoe UI", 9), ("Segoe UI Semibold", 10)
        self.head, self.sub, self.mono = ("Segoe UI Semibold", 18), ("Segoe UI Semibold", 11), ("Consolas", 9)
        s = self.style = ttk.Style(root)
        s.theme_use("clam")
        s.configure(".", background=PAPER, foreground=INK, font=self.body)
        self._button("Primary", CORAL, CORAL, CORAL_HOT, "#e9ebf3", INK, FAINT)
        self._button("Plain", PAPER, LINE, FIELD, PAPER, INK, FAINT)
        s.configure("Vertical.TScrollbar", background=LINE, troughcolor=PAPER, bordercolor=PAPER, arrowcolor=SOFT, lightcolor=LINE, darkcolor=LINE)
        s.configure("Work.Horizontal.TProgressbar", background=CORAL, troughcolor=FIELD, bordercolor=FIELD, lightcolor=CORAL, darkcolor=CORAL,
                    thickness=self.px(12))
        s.configure("TCheckbutton", background=PAPER, focuscolor=CORAL)
        s.map("TCheckbutton", background=[("active", PAPER)])
        s.configure("TCombobox", padding=self.px(5), arrowsize=self.px(14), bordercolor=LINE, lightcolor=PAPER, darkcolor=PAPER)
        s.map("TCombobox", fieldbackground=[("readonly", PAPER)], foreground=[("readonly", INK)], bordercolor=[("focus", CORAL)],
              selectbackground=[("readonly", PAPER)], selectforeground=[("readonly", INK)])
        s.configure("TEntry", padding=self.px(5), bordercolor=LINE, lightcolor=PAPER)
        root.option_add("*TCombobox*Listbox.font", self.body)
        box = lambda edge, width, fill: self._rounded(f"card{edge}{fill}", edge, width, fill, 8)
        for name, fill in (("Card", PAPER), ("Tint", FIELD)):
            s.element_create(f"{name}.box", "image", box(LINE if fill == PAPER else FIELD, 1, fill), ("focus", box(INK, 2, fill)),
                             ("alternate", box(GOOD, 2, fill)), ("selected", box(CORAL, 2, fill)), border=self.px(10), sticky="nsew")
            s.layout(f"{name}.TFrame", [(f"{name}.box", {"sticky": "nsew"})])
            s.configure(f"{name}.TFrame", background=PAPER)

    def px(self, n):
        return round(n * self.scale)

    def photo(self, key, make):
        if key not in self._keep:
            b = io.BytesIO()
            make().save(b, "PNG")
            self._keep[key] = tk.PhotoImage(master=self.root, data=b.getvalue())
        return self._keep[key]

    def _rounded(self, key, edge, width, fill, radius):
        def make():
            n, k = self.px(28), 4
            im = Image.new("RGBA", (n * k, n * k))
            ImageDraw.Draw(im).rounded_rectangle((0, 0, n * k - 1, n * k - 1), self.px(radius) * k, fill=fill, outline=edge, width=self.px(width) * k)
            return im.resize((n, n), Image.LANCZOS)
        return self.photo(f"round-{key}-{width}-{radius}", make)

    def _button(self, name, fill, edge, hot, off, text, off_text):
        s = self.style
        im = lambda f, e, w=1: self._rounded(f"b{f}{e}", e, w, f, 6)
        s.element_create(f"{name}.face", "image", im(fill, edge), ("disabled", im(off, "#dfe3ee")), ("pressed", im(hot, INK)),
                         ("focus", im(fill, INK, 2)), ("active", im(hot, edge)), border=self.px(8), sticky="nsew")
        s.layout(f"{name}.TButton", [(f"{name}.face", {"sticky": "nsew", "children": [("Button.padding", {"sticky": "nsew", "children": [
            ("Button.label", {"sticky": "nsew"})]})]})])
        s.configure(f"{name}.TButton", padding=(self.px(12), self.px(2)), font=self.bold, foreground=text, background=PAPER, anchor="center")
        s.map(f"{name}.TButton", foreground=[("disabled", off_text)], background=[("active", PAPER)])

    def mark(self, kind, side=18, back=PAPER):
        """ok, bad, warn, wait, todo, now: the round signs; on, off: the choice's button."""
        def make():
            n, k = self.px(side), 6
            im = Image.new("RGBA", (n * k, n * k))
            d, u = ImageDraw.Draw(im), n * k / 18
            ring = lambda fill, edge, w: d.ellipse((u, u, 17 * u, 17 * u), fill=fill, outline=edge, width=round(w * u))
            line = lambda pts, c: d.line([(x * u, y * u) for x, y in pts], fill=c, width=round(2 * u), joint="curve")
            if kind == "ok":
                ring(GOOD, GOOD, 1); line(((5, 9.3), (8, 12.2), (13, 6.4)), PAPER)
            elif kind == "bad":
                ring(BAD, BAD, 1); line(((6, 6), (12, 12)), PAPER); line(((12, 6), (6, 12)), PAPER)
            elif kind == "warn":
                ring(WARN, WARN, 1); line(((9, 4.6), (9, 10)), PAPER); d.ellipse((7.9 * u, 11.8 * u, 10.1 * u, 14 * u), fill=PAPER)
            elif kind == "wait":
                ring(None, FAINT, 1.4); line(((9, 5), (9, 9.4), (12, 11)), FAINT)
            elif kind == "todo":
                ring(None, LINE if back == PAPER else "#56608a", 1.4)
            elif kind == "now":
                ring(None, CORAL, 1.6); d.ellipse((5.4 * u, 5.4 * u, 12.6 * u, 12.6 * u), fill=CORAL)
            elif kind == "on":
                ring(PAPER, CORAL, 5)
            elif kind == "off":
                ring(PAPER, FAINT, 1.4)
            return im.resize((n, n), Image.LANCZOS)
        return self.photo(f"mark-{kind}-{side}-{back}", make)
