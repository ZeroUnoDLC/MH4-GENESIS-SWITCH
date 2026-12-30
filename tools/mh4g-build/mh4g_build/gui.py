"""The guided window of mh4g-genesis.exe: one question per page, each file checked as soon as it is chosen, the progress in plain
words and the technical log behind a button. It only collects the answers and calls the same run() as the command line."""
import argparse
import ctypes
import os
import queue
import re
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

from . import VERSION, drives, messages, picker, progress, texts, textures, winpipe
from .errors import Refusal
from .runner import Cancelled, Runner
from .theme import BAD, CORAL, FAINT, FIELD, GOOD, INK, NIGHT, PALE, PAPER, SOFT, Theme, WARN, badge, logo

NEED_CARD = 3 << 30
PAGES = {"game": ("start", "files", "textures", "target", "review", "work"), "textures": ("start", "textures", "target", "review", "work")}


class Lines:
    """What the build prints, one line at a time, for the window; it is also where a cancelled build finds out."""

    def __init__(self, put, runner):
        self.put, self.runner, self.rest = put, runner, ""

    def write(self, text):
        if self.runner.stopped:
            raise Cancelled()
        *lines, self.rest = (self.rest + text).split("\n")
        for line in lines:
            self.put(line)
        return len(text)

    def __call__(self, text):
        self.write(str(text) + "\n")

    def flush(self):
        pass


def shareable(lines, home=None):
    """The log as the player may post it: without the name of their Windows user, which is part of many paths."""
    home = home or os.path.expanduser("~")
    text = "\n".join(lines)
    for way in {home, home.replace("\\", "/"), home.replace("\\", "\\\\")}:
        text = re.sub(re.escape(way), "~", text, flags=re.I)
    return f"mh4g-genesis {VERSION}\n{text}\n"


def _raise_in(thread, kind):
    """Makes a thread raise `kind` at its next Python instruction: the translator is one long Python program with few prints."""
    if thread.is_alive():
        ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(thread.ident), ctypes.py_object(kind))


class App:
    def __init__(self, args, run, payload, visible=True):
        self.args, self.run, self.payload = args, run, payload
        try:                                                      # sharp text on screens with a scale; the taskbar's own group
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ZeroUnoDLC.MH4Genesis")
        except (AttributeError, OSError):
            pass
        root = self.root = tk.Tk()
        root.withdraw()
        self.th = th = Theme(root)
        self.lang = args.lang or texts.windows_language()
        self.q = queue.Queue()
        self.mode = "textures" if args.textures_only else "game"
        self.page = "start"
        self.files = {"base": args.base or "", "update": args.update or ""}
        self.checks = {r: self._check(r, p) for r, p in self.files.items()}
        self.tex_on = bool(args.textures) or args.textures_only
        self.tex_path, self.pack, self.pack_no = args.textures or "", None, None
        self.pack_wait, self.ticket = False, 0
        self.leave = ", ".join(args.exclude_dir)
        self.kind = "folder" if args.out else "sd"
        self.letter, self.cards, self.out = (args.sd or "")[:1].upper(), None, args.out or ""
        self.replace = bool(args.replace_textures)
        self.anyway = bool(args.allow_unknown_romfs)
        self.worker = self.runner = self.tracker = self.result = self.why = None
        self.log, self.details = [], False
        root.configure(bg=PAPER)
        root.iconphoto(True, *[th.photo(f"icon{s}", lambda s=s: badge(s)) for s in (16, 32, 48, 256)])
        w, h = th.px(1000), th.px(660)
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        w, h = min(w, sw - 40), min(h, sh - th.px(90))
        root.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 2 - th.px(24))}")
        root.minsize(min(w, th.px(860)), min(h, th.px(520)))
        root.protocol("WM_DELETE_WINDOW", self.leave_program)
        root.bind("<Destroy>", lambda e: e.widget is root and self.again and root.after_cancel(self.again))
        self.again = None
        self._frame()
        self.show("start")
        if self.tex_path:
            self.look_at_pack()
        if visible:
            root.deiconify()
        self.pump()

    def t(self, key, **values):
        return texts.get(key, self.lang, **values)

    # ---- the frame: the side with the logo and the steps, the page, the buttons ----
    def _frame(self):
        th, px = self.th, self.th.px
        self.side = tk.Frame(self.root, bg=NIGHT, width=px(236))
        self.side.pack(side="left", fill="y")
        self.side.pack_propagate(False)
        right = tk.Frame(self.root, bg=PAPER)
        right.pack(side="left", fill="both", expand=True)
        self.foot = tk.Frame(right, bg=PAPER)
        self.foot.pack(side="bottom", fill="x")
        tk.Frame(right, bg=FIELD, height=px(2)).pack(side="bottom", fill="x")
        self.canvas = tk.Canvas(right, bg=PAPER, highlightthickness=0, borderwidth=0)
        self.bar = ttk.Scrollbar(right, orient="vertical", command=self.canvas.yview)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.body = tk.Frame(self.canvas, bg=PAPER)
        self.inside = self.canvas.create_window(0, 0, anchor="nw", window=self.body)
        self.canvas.bind("<Configure>", lambda e: (self.canvas.itemconfigure(self.inside, width=e.width), self._fit()))
        self.body.bind("<Configure>", lambda e: self._fit())
        self.root.bind_all("<MouseWheel>", self._wheel)

    def _fit(self):
        need, have = self.body.winfo_reqheight(), self.canvas.winfo_height()
        self.canvas.configure(scrollregion=(0, 0, 1, max(need, have)))
        if need > have > 1 and not self.bar.winfo_ismapped():
            self.bar.pack(side="right", fill="y", before=self.canvas)
        elif need <= have and self.bar.winfo_ismapped():
            self.bar.pack_forget()

    def _wheel(self, e):
        if self.bar.winfo_ismapped() and not isinstance(e.widget, (tk.Text, str)):
            self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")

    def _side(self):
        th, px = self.th, self.th.px
        for c in self.side.winfo_children():
            c.destroy()
        tk.Label(self.side, image=th.photo("logo", lambda: logo(px(128))), bg=NIGHT).pack(pady=(px(22), px(8)))
        tk.Label(self.side, text="MH4 Genesis", bg=NIGHT, fg=PAPER, font=("Segoe UI Semibold", 15)).pack()
        tk.Label(self.side, text=self.t("side_note", v=VERSION), bg=NIGHT, fg=FAINT, font=th.small, justify="center").pack(pady=(px(2), px(20)))
        order = PAGES[self.mode]
        at = order.index(self.page)
        for i, name in enumerate(order):
            state = "ok" if i < at or self.result == 0 else "now" if i == at else "todo"
            row = tk.Frame(self.side, bg=NIGHT)
            row.pack(fill="x", padx=px(24), pady=px(5))
            tk.Label(row, image=th.mark(state, 18, NIGHT), bg=NIGHT).pack(side="left")
            tk.Label(row, text=self.t("step_" + name), bg=NIGHT, fg=PAPER if i == at else PALE if i < at else FAINT,
                     font=th.bold if i == at else th.body).pack(side="left", padx=px(10))
        row = tk.Frame(self.side, bg=NIGHT)
        row.pack(side="bottom", pady=px(16))
        for i, (code, name) in enumerate((("es", "Español"), ("en", "English"))):
            if i:
                tk.Label(row, text="|", bg=NIGHT, fg=FAINT, font=th.small).pack(side="left")
            on = code == self.lang
            b = tk.Button(row, text=name, bg=NIGHT, fg=PAPER if on else FAINT, activebackground=NIGHT, activeforeground=PAPER, relief="flat", bd=0,
                          font=("Segoe UI Semibold", 9) if on else th.small, cursor="hand2", command=lambda c=code: self.speak(c))
            b.pack(side="left", padx=px(6))

    def speak(self, lang):
        if lang != self.lang:
            self.lang = lang
            self.show(self.page)

    def show(self, page):
        """Draws a page from the answers so far; also used to draw it again after one of them changes."""
        same = page == self.page
        top = self.canvas.yview()[0] if same else 0.0
        self.page = page
        self.root.title(self.t("title"))
        self._side()
        for c in self.body.winfo_children() + self.foot.winfo_children():
            c.destroy()
        px = self.th.px
        self.at = tk.Frame(self.body, bg=PAPER)
        self.at.pack(fill="both", expand=True, padx=px(34), pady=(px(26), px(16)))
        getattr(self, "page_" + page)()
        self.root.update_idletasks()
        self._fit()
        self.canvas.yview_moveto(top)

    # ---- small pieces ----
    def text(self, parent, text, font=None, fg=INK, pady=0, bg=PAPER, padx=0, **pack):
        lab = tk.Label(parent, text=text, bg=bg, fg=fg, font=font or self.th.body, justify="left", anchor="w")
        lab.bind("<Configure>", lambda e: lab.configure(wraplength=max(60, e.width - 2)))
        lab.pack(**dict(dict(fill="x", pady=pady, padx=padx), **pack))
        return lab

    def heading(self, key):
        self.text(self.at, self.t(key), self.th.head, pady=(0, self.th.px(10)))

    def sign(self, parent, kind, text, pady=0, bg=PAPER, font=None, side=18):
        """A round sign and what it says."""
        row = tk.Frame(parent, bg=bg)
        row.pack(fill="x", pady=pady)
        tk.Label(row, image=self.th.mark(kind, side, bg), bg=bg).pack(side="left", anchor="n", pady=self.th.px(1))
        colour = {"ok": GOOD, "bad": BAD, "warn": WARN}.get(kind, SOFT)
        return self.text(row, text, font, colour, bg=bg, side="left", expand=True, padx=(self.th.px(8), 0))

    def bullets(self, parent, text, bg=PAPER, fg=INK, numbered=False):
        for i, line in enumerate(text.split("\n"), 1):
            row = tk.Frame(parent, bg=bg)
            row.pack(fill="x", pady=self.th.px(2 if not numbered else 5))
            tk.Label(row, text=f"{i}." if numbered else "•", bg=bg, fg=CORAL if not numbered else INK, font=self.th.bold, width=2, anchor="w").pack(
                side="left", anchor="n")
            self.text(row, line, bg=bg, fg=fg, side="left", expand=True)

    def card(self, parent=None, tint=False, pady=(0, 10)):
        px = self.th.px
        box = ttk.Frame(parent or self.at, style="Tint.TFrame" if tint else "Card.TFrame", padding=(px(16), px(12)))
        box.pack(fill="x", pady=(px(pady[0]), px(pady[1])))
        return box

    def button(self, parent, key, do, style="Plain", on=True, **pack):
        b = ttk.Button(parent, text=self.t(key) if key in texts.T else key, style=style + ".TButton", command=do, cursor="hand2")
        if not on:
            b.state(["disabled"])
        b.pack(**dict(dict(side="left"), **pack))
        return b

    def choice(self, title, text, on, pick, parent=None):
        """A big two-line option: the whole box can be pressed, and also Space or Enter from the keyboard."""
        px, box = self.th.px, self.card(parent)
        box.configure(takefocus=1, cursor="hand2")
        if on:
            box.state(["selected"])
        tk.Label(box, image=self.th.mark("on" if on else "off", 20), bg=PAPER).pack(side="left", anchor="n", pady=px(1), padx=(0, px(12)))
        col = tk.Frame(box, bg=PAPER)
        col.pack(side="left", fill="x", expand=True)
        self.text(col, title, self.th.sub)
        self.text(col, text, fg=SOFT)

        def press(_=None):
            if not on:
                pick()

        def bind(w):
            w.bind("<Button-1>", press)
            for c in w.winfo_children():
                bind(c)
        bind(box)
        box.bind("<space>", press)
        box.bind("<Return>", press)
        box.bind("<FocusIn>", lambda e: box.state(["focus"]))
        box.bind("<FocusOut>", lambda e: box.state(["!focus"]))
        return box

    def buttons(self, back=True, forward="next", why="", go=None):
        """The bottom row. A button that cannot be pressed yet always has its reason next to it."""
        px = self.th.px
        inner = tk.Frame(self.foot, bg=PAPER)
        inner.pack(fill="x", padx=px(34), pady=px(14))
        order = PAGES[self.mode]
        i = order.index(self.page)
        if back and i:
            self.button(inner, "back", lambda: self.show(order[i - 1]))
        if forward:
            b = self.button(inner, forward, go or (lambda: self.show(order[i + 1])), "Primary", not why, side="right")
            if not why:
                b.focus_set()
                b.bind("<Return>", lambda e: b.invoke())
        if why:
            tk.Label(inner, text=why, bg=PAPER, fg=SOFT, font=self.th.small).pack(side="right", padx=px(14))

    def set(self, **values):
        for k, v in values.items():
            setattr(self, k, v)
        self.show(self.page)

    # ---- start ----
    def page_start(self):
        px = self.th.px
        self.heading("start_h")
        self.text(self.at, self.t("start_p"), fg=SOFT, pady=(0, px(14)))
        self.choice(self.t("do_game"), self.t("do_game_p"), self.mode == "game", lambda: self.set(mode="game", tex_on=bool(self.pack)))
        self.choice(self.t("do_tex"), self.t("do_tex_p"), self.mode == "textures", lambda: self.set(mode="textures", tex_on=True))
        self.text(self.at, self.t("need_h"), self.th.sub, pady=(px(8), px(4)))
        self.bullets(self.at, self.t("need_game" if self.mode == "game" else "need_tex"))
        row = tk.Frame(self.at, bg=PAPER)
        row.pack(fill="x", side="bottom", pady=(px(14), 0))
        self.text(row, self.t("credits"), self.th.small, SOFT)
        link = tk.Label(row, text=self.t("licences"), bg=PAPER, fg="#a8321a", font=("Segoe UI", 9, "underline"), cursor="hand2")
        link.pack(anchor="w", pady=(px(2), 0))
        link.bind("<Button-1>", lambda e: self.open(os.path.join(self.payload, "notices")))
        self.buttons(back=False)

    # ---- the game's files ----
    @staticmethod
    def _check(role, path):
        """None (nothing chosen), 'ok' or the reason it is not the file wanted here."""
        if not path:
            return None
        try:
            found, problem = picker.look(path)
        except OSError:
            return "missing"
        return problem or ("ok" if found == role else "unknown")

    def page_files(self):
        px = self.th.px
        self.heading("files_h")
        self.text(self.at, self.t("files_p"), fg=SOFT, pady=(0, px(14)))
        for role in ("base", "update"):
            path, state = self.files[role], self.checks[role]
            box = self.card()
            if state == "ok":
                box.state(["alternate"])
            right = tk.Frame(box, bg=PAPER)
            right.pack(side="right", anchor="n", padx=(px(12), 0))
            self.button(right, "change" if path else "choose", lambda r=role: self.pick_file(r), "Plain" if path else "Primary")
            col = tk.Frame(box, bg=PAPER)
            col.pack(side="left", fill="x", expand=True)
            self.text(col, self.t("slot_" + role), self.th.sub)
            self.text(col, os.path.basename(path) if path else self.t(f"slot_{role}_p"), fg=INK if path else SOFT)
            if state:
                self.sign(col, "ok" if state == "ok" else "bad", self.t("ok_" + role) if state == "ok" else self.t("bad_" + state), pady=(px(6), 0))
        if getattr(self, "files_note", ""):
            self.sign(self.at, "warn", self.files_note, pady=(px(2), 0))
        missing = [r for r in ("base", "update") if self.checks[r] != "ok"]
        why = "" if not missing else self.t("hint_files") if len(missing) == 2 else self.t("hint_file", what=self.t("slot_" + missing[0]))
        self.buttons(why=why)

    def pick_file(self, role):
        kinds = "*.3ds *.cci *.cxi" if role == "base" else "*.cia"
        path = filedialog.askopenfilename(parent=self.root, title=self.t("slot_" + role),
                                          filetypes=[(self.t("kind_dump"), kinds), (self.t("kind_all"), "*.*")])
        if path:
            self.take_file(role, os.path.normpath(path))

    def take_file(self, role, path):
        """Puts the file where it belongs: when it is the other one of the two, it goes to the other's place."""
        try:
            found = picker.look(path)[0]
        except OSError:
            found = None
        other = {"base": "update", "update": "base"}[role]
        self.files_note = ""
        if found == other and self.checks[other] != "ok":
            role = other
        elif found == other:
            self.files_note = self.t("bad_twice", what=self.t("slot_" + role))
            return self.show("files")
        self.files[role], self.checks[role] = path, self._check(role, path)
        self.show("files")

    # ---- the textures ----
    def page_textures(self):
        px, only = self.th.px, self.mode == "textures"
        self.heading("tex_only_h" if only else "tex_h")
        if not only:
            self.choice(self.t("tex_none"), self.t("tex_none_p"), not self.tex_on, lambda: self.set(tex_on=False))
            self.choice(self.t("tex_have"), self.t("tex_have_p"), self.tex_on, lambda: self.set(tex_on=True))
        else:
            self.text(self.at, self.t("tex_have_p"), fg=SOFT, pady=(0, px(12)))
        if self.tex_on:
            row = tk.Frame(self.at, bg=PAPER)
            row.pack(fill="x", pady=(px(2), px(8)))
            self.button(row, "tex_folder", self.pick_pack_folder, "Plain" if self.tex_path else "Primary")
            self.button(row, "tex_file", self.pick_pack_file, "Plain" if self.tex_path else "Primary", padx=px(10))
            if self.tex_path:
                self._pack_state()
            how = self.card(tint=True, pady=(6, 0))
            self.text(how, self.t("tex_how_h"), self.th.sub, bg=FIELD, pady=(0, px(6)))
            tk.Label(how, text=self.t("tex_tree"), bg=FIELD, fg=INK, font=self.th.mono, justify="left", anchor="w").pack(fill="x", pady=(0, px(8)))
            self.bullets(how, self.t("tex_rules"), bg=FIELD)
            if self.pack and self.pack.kind != "hdpk":
                self._leave_out()
        why = "" if not self.tex_on or self.pack else self.t("hint_tex_only" if only else "hint_tex")
        self.buttons(why=why)

    def _pack_state(self):
        px = self.th.px
        self.text(self.at, os.path.basename(self.tex_path.rstrip("\\/")), self.th.bold)
        if self.pack_wait:
            self.sign(self.at, "wait", self.t("tex_wait"), pady=(px(4), px(6)))
        elif self.pack_no:
            self.sign(self.at, "bad", self.reason(self.pack_no), pady=(px(4), px(6)))
        elif self.pack:
            p = self.pack
            self.sign(self.at, "ok", self.t("tex_ok_hdpk" if p.kind == "hdpk" else "tex_ok", n=texts.number(p.textures, self.lang),
                                            mb=texts.size(p.estimate, self.lang)), pady=(px(4), px(2)))
            skipped = {k: n for k, n in p.ignored.items() if k != "other"}
            if skipped:
                why = "; ".join(self.t("why_" + k, n=texts.number(n, self.lang)) for k, n in sorted(skipped.items(), key=lambda x: -x[1]))
                self.sign(self.at, "warn", self.t("tex_skipped", n=texts.number(sum(skipped.values()), self.lang), why=why), pady=(0, px(4)))

    def _leave_out(self):
        px = self.th.px
        self.text(self.at, self.t("tex_leave"), fg=SOFT, pady=(px(14), px(4)))
        row = tk.Frame(self.at, bg=PAPER)
        row.pack(fill="x", pady=(0, px(6)))
        entry = ttk.Entry(row, font=self.th.body)
        entry.insert(0, self.leave)
        entry.pack(side="left", fill="x", expand=True, padx=(0, px(8)))

        def apply(_=None):
            self.leave = entry.get()
            self.look_at_pack()
        entry.bind("<Return>", apply)
        self.button(row, "tex_leave_do", apply)

    def pick_pack_folder(self):
        path = filedialog.askdirectory(parent=self.root, title=self.t("tex_only_h"), mustexist=True)
        if path:
            self.take_pack(path)

    def pick_pack_file(self):
        path = filedialog.askopenfilename(parent=self.root, title=self.t("tex_only_h"),
                                          filetypes=[(self.t("kind_pack"), "*.zip *.hdpk *.rar *.7z"), (self.t("kind_all"), "*.*")])
        if path:
            self.take_pack(path)

    def take_pack(self, path):
        self.tex_path, self.leave = os.path.normpath(path), ""
        self.look_at_pack()

    def excluded(self):
        return [x.strip() for x in self.leave.split(",") if x.strip()]

    def look_at_pack(self):
        """A pack may hold tens of thousands of files: they are read apart, and only the last answer asked for counts."""
        self.pack = self.pack_no = None
        self.pack_wait, self.ticket = True, self.ticket + 1
        ticket, path, leave = self.ticket, self.tex_path, self.excluded()

        def look():
            try:
                got = textures.examine(path, leave)
            except Refusal as r:
                got = r
            except Exception as e:
                got = Refusal(f"the pack could not be read: {e}", f"no se pudo leer el paquete: {e}", key="pack-read")
            self.q.put(("pack", ticket, got))
        threading.Thread(target=look, daemon=True).start()
        if self.page == "textures":
            self.show("textures")

    def reason(self, refusal):
        text = refusal.es if self.lang == "es" else refusal.en
        return text[:1].upper() + text[1:] + ("" if text.rstrip().endswith((".", "?", "!")) else ".")

    # ---- where to ----
    def need(self):
        return (NEED_CARD if self.mode == "game" else 0) + (self.pack.estimate if self.tex_on and self.pack else 0)

    def page_target(self):
        px = self.th.px
        self.heading("target_h")
        if self.cards is None:
            self.cards = []
        self.choice(self.t("to_sd"), self.t("to_sd_p"), self.kind == "sd", lambda: self.set(kind="sd", replace=False))
        why, root = "", None
        size = lambda n: texts.size(n, self.lang)
        if self.kind == "sd":
            good = winpipe.eligible_targets(self.cards, self.need())
            if good and self.letter not in [d["letter"] for d in good]:
                self.letter = good[0]["letter"]
            zone = tk.Frame(self.at, bg=PAPER)
            zone.pack(fill="x", padx=px(8), pady=(0, px(12)))
            if good:
                line = lambda d: self.t("sd_line", letter=d["letter"], label=d["label"] or self.t("sd_nolabel"), free=size(d["free"]))
                box = ttk.Combobox(zone, state="readonly", values=[line(d) for d in good], font=self.th.body)
                box.current([d["letter"] for d in good].index(self.letter))
                box.pack(fill="x")
                box.bind("<<ComboboxSelected>>", lambda e: self.set(letter=good[box.current()]["letter"], replace=False))
                root = self.letter + ":\\"
                looks = winpipe.looks_like_switch(root)
                self.sign(zone, "ok" if looks else "warn", self.t("sd_ok" if looks else "sd_doubt"), pady=(px(8), 0))
            else:
                bad = [(d, winpipe.card_problem(d, self.need())) for d in self.cards]
                bad = [(d, p) for d, p in bad if p in ("format", "space")]
                for d, p in bad:
                    self.sign(zone, "bad", self.t("sd_" + p, letter=d["letter"], **({"free": size(d["free"]), "need": size(self.need())} if p == "space" else {})),
                              pady=(px(4), 0))
                if not bad:
                    self.sign(zone, "wait", self.t("sd_searching"))
                why = self.t("hint_sd")
        self.choice(self.t("to_folder"), self.t("to_folder_p"), self.kind == "folder", lambda: self.set(kind="folder", replace=False))
        if self.kind == "folder":
            zone = tk.Frame(self.at, bg=PAPER)
            zone.pack(fill="x", padx=px(8))
            row = tk.Frame(zone, bg=PAPER)
            row.pack(fill="x")
            self.button(row, "folder_pick", self.pick_out, "Plain" if self.out else "Primary")
            if self.out:
                self.text(row, self.out, self.th.bold, side="left", expand=True, padx=(px(12), 0))
                free = drives.free_bytes(os.path.splitdrive(self.out)[0] + "\\")
                if free < self.need():
                    why = self.t("folder_space", free=size(free), need=size(self.need()))
                    self.sign(zone, "bad", why, pady=(px(8), 0))
                    why = self.t("hint_folder")
                else:
                    self.sign(zone, "ok", self.t("folder_ok"), pady=(px(8), 0))
                    root = os.path.join(self.out, "sd")
            else:
                why = self.t("hint_folder")
        if root and self.tex_on and self.pack:
            try:
                there = [n for n in textures.installed(root) if n.lower() != (self.pack.name + ".hdpk").lower()]
            except OSError:
                there = []
            if there:
                zone = self.card(pady=(10, 0))
                self.sign(zone, "warn", self.t("tex_there", name=there[0]))
                tick = tk.BooleanVar(value=self.replace)
                self._tick = tick
                ttk.Checkbutton(zone, text=self.t("tex_replace"), variable=tick, command=lambda: self.set(replace=tick.get())).pack(anchor="w", pady=(px(6), 0))
                why = why or ("" if self.replace else self.t("hint_replace"))
        self.buttons(why=why)
        self._watch_cards()

    def _watch_cards(self):
        if getattr(self, "_watching", False):
            return
        self._watching = True

        def look():
            self.q.put(("cards", drives.list_drives()))
        threading.Thread(target=look, daemon=True).start()

    def pick_out(self):
        path = filedialog.askdirectory(parent=self.root, title=self.t("to_folder"))
        if path:
            self.set(out=os.path.normpath(path), replace=False)

    # ---- review ----
    def page_review(self):
        px, tex = self.th.px, self.tex_on and self.pack
        self.heading("review_h")
        rows = []
        if self.mode == "game":
            rows += [("rev_game", os.path.basename(self.files["base"])), ("rev_update", os.path.basename(self.files["update"]))]
        rows.append(("rev_tex", f"{os.path.basename(self.tex_path)}  ({texts.number(tex.textures, self.lang)})" if tex else self.t("tex_none")))
        rows.append(("rev_to", self.t("rev_sd", letter=self.letter) if self.kind == "sd" else self.out))
        time = self.t("rev_time_game") + ("\n" + self.t("rev_time_tex") if tex and tex.kind != "hdpk" else "") if self.mode == "game" else self.t("rev_time_only")
        rows.append(("rev_time", time))
        box = self.card(pady=(8, 16))
        box.columnconfigure(1, weight=1)
        for i, (key, value) in enumerate(rows):
            tk.Label(box, text=self.t(key), bg=PAPER, fg=SOFT, font=self.th.body, anchor="nw").grid(row=i, column=0, sticky="nw", pady=px(5), padx=(0, px(20)))
            lab = tk.Label(box, text=value, bg=PAPER, fg=INK, font=self.th.bold, justify="left", anchor="nw")
            lab.grid(row=i, column=1, sticky="new", pady=px(5))
            lab.bind("<Configure>", lambda e, w=lab: w.configure(wraplength=max(60, e.width - 2)))
        self.bullets(self.at, self.t("rev_tips"))
        self.buttons(forward="begin", go=self.begin)

    # ---- the work ----
    def begin(self):
        a = argparse.Namespace(**vars(self.args))
        a.base, a.update = self.files["base"], self.files["update"]
        a.textures, a.textures_only = (self.tex_path if self.tex_on else None), self.mode == "textures"
        a.exclude_dir, a.replace_textures, a.allow_unknown_romfs = self.excluded(), self.replace, self.anyway
        a.sd, a.out = (self.letter + ":", None) if self.kind == "sd" else (None, self.out)
        self.runner, self.log, self.result, self.why = Runner(), [], None, None
        self.tracker = progress.Tracker(self.mode == "game", bool(a.textures), a.jobs or os.cpu_count() or 2)
        lines = Lines(lambda text: self.q.put(("line", text)), self.runner)

        def work():
            old, rc = sys.stdout, 1
            awake = getattr(ctypes.windll.kernel32, "SetThreadExecutionState", lambda f: 0)
            awake(0x80000001)                                     # the PC does not go to sleep half way (its screen may)
            sys.stdout = lines
            try:
                rc = self.run(a, lines, refused=lambda r: self.q.put(("why", r)), runner=self.runner)
            except Cancelled:
                rc = "stopped"
            finally:
                sys.stdout = old
                awake(0x80000000)
                self.q.put(("end", rc))
        self.worker = threading.Thread(target=work, daemon=True)
        self.worker.start()
        self.show("work")

    def page_work(self):
        if self.result is None:
            self._working()
        elif self.result == 0:
            self._done()
        else:
            self._failed()

    def _working(self):
        px, tr = self.th.px, self.tracker
        self.heading("work_h" if self.mode == "game" else "work_tex_h")
        self.meter = ttk.Progressbar(self.at, style="Work.Horizontal.TProgressbar", maximum=1000)
        self.meter.pack(fill="x", pady=(px(8), px(6)))
        self.left = self.text(self.at, "", fg=SOFT, pady=(0, px(14)))
        self.rows = {}
        for s in tr.stages:
            row = tk.Frame(self.at, bg=PAPER)
            row.pack(fill="x", pady=px(4))
            sign = tk.Label(row, bg=PAPER)
            sign.pack(side="left")
            name = tk.Label(row, text=self.t("s_" + s), bg=PAPER, font=self.th.body)
            name.pack(side="left", padx=px(10))
            self.rows[s] = (sign, name)
        self._details()
        inner = tk.Frame(self.foot, bg=PAPER)
        inner.pack(fill="x", padx=px(34), pady=px(14))
        self.stopper = self.button(inner, "cancel", self.ask_stop, on=not self.runner.stopped)
        self._step()

    def _details(self):
        px = self.th.px
        b = tk.Label(self.at, text=self.t("details_hide" if self.details else "details_show"), bg=PAPER, fg="#a8321a", font=("Segoe UI", 9, "underline"),
                     cursor="hand2")
        b.pack(anchor="w", pady=(px(14), px(4)))
        b.bind("<Button-1>", lambda e: self.set(details=not self.details))
        self.logbox = None
        if self.details:
            self.logbox = scrolledtext.ScrolledText(self.at, height=12, font=self.th.mono, bg=NIGHT, fg=PALE, relief="flat", wrap="word", padx=px(10), pady=px(8))
            self.logbox.pack(fill="both", expand=True)
            self.logbox.insert("end", "\n".join(self.log) + ("\n" if self.log else ""))
            self.logbox.configure(state="disabled")
            self.logbox.see("end")

    def _step(self):
        """The bar, the time and the signs, from the tracker."""
        tr = self.tracker
        if self.page != "work" or self.result is not None or not tr:
            return
        f = tr.fraction()
        self.meter["value"] = 1000 * f
        self.left["text"] = self.t("work_stop") if self.runner.stopped else self.t("work_left", pct=int(100 * f), left=progress.words(tr.seconds_left(), self.lang))
        done = tr.done()
        for s, (sign, name) in self.rows.items():
            now = s == tr.stage
            sign.configure(image=self.th.mark("ok" if s in done else "now" if now else "todo"))
            name.configure(fg=INK if now or s in done else FAINT, font=self.th.bold if now else self.th.body)

    def ask_stop(self):
        if self.result is None and messagebox.askyesno(self.t("cancel"), self.t("stop_q"), parent=self.root, icon="warning", default="no"):
            self.stop()

    def stop(self):
        if self.result is None and self.runner and not self.runner.stopped:
            threading.Thread(target=self.runner.stop, daemon=True).start()
            _raise_in(self.worker, Cancelled)
            if self.page == "work":
                self.stopper.state(["disabled"])
                self.left["text"] = self.t("work_stop")

    def leave_program(self):
        if self.worker and self.result is None:
            if not messagebox.askyesno(self.t("cancel"), self.t("stop_q"), parent=self.root, icon="warning", default="no"):
                return
            self.stop()
            self.worker.join(20)
        self.root.destroy()

    # ---- the end ----
    def _done(self):
        px, folder = self.th.px, self.kind == "folder"
        self.heading("done_h" if self.mode == "game" else "done_tex_h")
        steps = [self.t("done_copy" if folder else "done_eject"), self.t("done_open"), self.t("done_pick")]
        steps.append(self.t("done_first"))
        if self.tex_on and self.pack:
            steps.append(self.t("done_tex"))
        self.bullets(self.at, "\n".join(steps), numbered=True)
        box = self.card(tint=True, pady=(12, 10))
        self.text(box, self.t("done_keys"), bg=FIELD)
        if self.mode == "game":
            self.sign(self.at, "warn", self.t("done_never"), pady=(px(2), 0), font=self.th.bold)
        self._details()
        inner = tk.Frame(self.foot, bg=PAPER)
        inner.pack(fill="x", padx=px(34), pady=px(14))
        if folder:
            self.button(inner, "open_folder", lambda: self.open(os.path.join(self.out, "sd")))
        self.button(inner, "close", self.root.destroy, "Primary", side="right")

    def _failed(self):
        px, key = self.th.px, self.why.key if self.why else ""
        stopped = self.result == "stopped"
        self.heading("stopped_h" if stopped else "fail_h")
        if stopped:
            self.text(self.at, self.t("stopped_p"), fg=SOFT)
        else:
            self.sign(self.at, "bad", self.reason(self.why) if self.why else self.t("fail_h"), pady=(px(4), px(14)))
            box = self.card(tint=True)
            self.text(box, self.t("fail_do"), self.th.sub, bg=FIELD, pady=(0, px(4)))
            self.text(box, self.t(texts.fix_for(key)), bg=FIELD)
        self._details()
        inner = tk.Frame(self.foot, bg=PAPER)
        inner.pack(fill="x", padx=px(34), pady=px(14))
        order = PAGES[self.mode]
        self.button(inner, "back", lambda: self.show(order[order.index("work") - 1]))
        if not stopped:
            b = self.button(inner, "fail_copy", None, padx=px(10))
            b.configure(command=lambda: (self.root.clipboard_clear(), self.root.clipboard_append(shareable(self.log)), b.configure(text=self.t("fail_copied"))))
        if key == "romfs-unknown":
            self.button(inner, "fail_anyway", lambda: (setattr(self, "anyway", True), self.begin()), side="right")
        else:
            self.button(inner, "fail_retry", self.begin, "Primary", side="right")

    @staticmethod
    def open(path):
        try:
            os.startfile(path)
        except OSError:
            pass

    # ---- what the other threads say ----
    def pump(self):
        fresh = []
        try:
            while True:
                kind, *what = self.q.get_nowait()
                if kind == "line":
                    self.log.append(what[0])
                    fresh.append(what[0])
                    self.tracker.feed(what[0])
                elif kind == "why":
                    self.why = what[0]
                elif kind == "end":
                    self.result = what[0]
                    if self.result == 0:
                        self.tracker.finish()
                    self.show("work")
                    fresh = []
                    self.ended()
                elif kind == "pack" and what[0] == self.ticket:
                    self.pack_wait_done(what[1])
                elif kind == "cards":
                    self._watching = False
                    if what[0] != self.cards:
                        self.cards = what[0]
                        if self.page == "target":
                            self.show("target")
                    if self.page == "target":
                        self.root.after(2000, lambda: self.page == "target" and self._watch_cards())
        except queue.Empty:
            pass
        if fresh and self.details and self.logbox and self.logbox.winfo_exists():
            self.logbox.configure(state="normal")
            self.logbox.insert("end", "\n".join(fresh) + "\n")
            self.logbox.configure(state="disabled")
            self.logbox.see("end")
        if self.worker and self.result is None:
            self._step()
        self.again = self.root.after(200, self.pump)

    def pack_wait_done(self, got):
        self.pack_wait = False
        self.pack, self.pack_no = (None, got) if isinstance(got, Refusal) else (got, None)
        if self.page == "textures":
            self.show("textures")

    def ended(self):
        if self.args.selftest_gui:
            dest = os.environ.get("MH4G_GUI_LOG")
            if dest:
                with open(dest, "w", encoding="utf-8") as f:
                    f.write("\n".join([messages.credits()] + self.log) + f"\nresult: {self.result}\n")
            self.root.after(300, self.root.destroy)


def main(args, run, payload):
    app = App(args, run, payload)
    if args.selftest_gui:                                         # the packaged program tests itself with the answers of its command line
        app.root.after(400, app.begin)
    app.root.mainloop()
    return app.result if app.result in (1, 2) else 0
