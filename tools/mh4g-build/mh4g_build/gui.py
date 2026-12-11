"""The window: choose the base game, the update and the SD drive (or an output folder), one Build button, a progress log."""
import argparse
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

from . import drives, messages, winpipe


class Writer:
    def __init__(self, q):
        self.q = q

    def __call__(self, text):
        self.q.put(str(text))


def main(args, run, payload):
    root = tk.Tk()
    root.title("MH4 Genesis (modified): build your own copy")
    root.geometry("820x560")
    q = queue.Queue()
    base, update, out = tk.StringVar(value=args.base or ""), tk.StringVar(value=args.update or ""), tk.StringVar(value=args.out or "")
    target_kind = tk.StringVar(value="sd" if args.sd or not args.out else "folder")
    sd = tk.StringVar(value=args.sd or "")
    allow = tk.BooleanVar(value=bool(args.allow_unknown_romfs))
    status = {"rc": None}

    f = ttk.Frame(root, padding=8)
    f.pack(fill="both", expand=True)

    def row(r, label, var, cmd):
        ttk.Label(f, text=label).grid(row=r, column=0, sticky="w")
        ttk.Entry(f, textvariable=var, width=70).grid(row=r, column=1, sticky="we", padx=4)
        ttk.Button(f, text="Browse...", command=cmd).grid(row=r, column=2)

    row(0, "Base game (.3ds .cci .cxi):", base, lambda: base.set(filedialog.askopenfilename(filetypes=[("3DS dump", "*.3ds *.cci *.cxi"), ("all", "*.*")]) or base.get()))
    row(1, "Update v1.1.0 (.cia):", update, lambda: update.set(filedialog.askopenfilename(filetypes=[("CIA", "*.cia"), ("all", "*.*")]) or update.get()))
    ttk.Radiobutton(f, text="Copy to the SD card:", variable=target_kind, value="sd").grid(row=2, column=0, sticky="w")
    cb = ttk.Combobox(f, textvariable=sd, width=40, state="readonly")
    cb.grid(row=2, column=1, sticky="w", padx=4)

    def refresh():
        ds = winpipe.eligible_targets(drives.list_drives(), 3 << 30)
        cb["values"] = [f"{d['letter']}: {d['label']} ({d['fs']}, {d['free'] >> 30} GB free)" for d in ds]
        if ds and not sd.get():
            sd.set(cb["values"][0])

    ttk.Button(f, text="Refresh", command=refresh).grid(row=2, column=2)
    ttk.Radiobutton(f, text="Or save to a folder:", variable=target_kind, value="folder").grid(row=3, column=0, sticky="w")
    ttk.Entry(f, textvariable=out, width=70).grid(row=3, column=1, sticky="we", padx=4)
    ttk.Button(f, text="Browse...", command=lambda: out.set(filedialog.askdirectory() or out.get())).grid(row=3, column=2)
    ttk.Checkbutton(f, text="Accept a RomFS that is not the known one (untested)", variable=allow).grid(row=4, column=1, sticky="w")
    btn = ttk.Button(f, text="Build")
    btn.grid(row=5, column=1, pady=6, sticky="w")
    prog = ttk.Progressbar(f, mode="indeterminate")
    prog.grid(row=5, column=1, sticky="e", padx=4)
    logw = scrolledtext.ScrolledText(f, height=22, state="disabled", font=("Consolas", 9))
    logw.grid(row=6, column=0, columnspan=3, sticky="nsew")
    f.rowconfigure(6, weight=1)
    f.columnconfigure(1, weight=1)

    def pump():
        try:
            while True:
                t = q.get_nowait()
                logw.configure(state="normal"); logw.insert("end", t + "\n"); logw.see("end"); logw.configure(state="disabled")
        except queue.Empty:
            pass
        if status["rc"] is None:
            root.after(150, pump)
        else:
            prog.stop()
            btn.state(["!disabled"])
            pump_rest()

    def pump_rest():
        while not q.empty():
            t = q.get_nowait()
            logw.configure(state="normal"); logw.insert("end", t + "\n"); logw.see("end"); logw.configure(state="disabled")
        if status["rc"] == 0 and not args.selftest_gui:
            messagebox.showwarning("Done", "Done.\n\nThe program you built contains your own game's code: NEVER share it,\n"
                                   "nor the 'game' folder.")
        elif status["rc"] and not args.selftest_gui:
            messagebox.showerror("Not built", "The build stopped; the log says why.")
        if args.selftest_gui:
            import os
            dest = os.environ.get("MH4G_GUI_LOG")
            if dest:
                with open(dest, "w", encoding="utf-8") as fh:
                    fh.write(logw.get("1.0", "end"))
            root.after(300, root.destroy)

    def start():
        a = argparse.Namespace(**vars(args))
        a.base, a.update = base.get().strip(), update.get().strip()
        a.allow_unknown_romfs = allow.get()
        if target_kind.get() == "sd":
            a.sd, a.out = (sd.get()[:2] if sd.get() else None), None
        else:
            a.out, a.sd = out.get().strip() or None, None
        status["rc"] = None
        btn.state(["disabled"])
        prog.start(12)
        logw.configure(state="normal"); logw.delete("1.0", "end"); logw.configure(state="disabled")

        def work():
            status["rc"] = run(a, Writer(q))
        threading.Thread(target=work, daemon=True).start()
        root.after(150, pump)

    btn.configure(command=start)
    q.put(messages.credits().rstrip())
    if args.selftest_gui:
        q.put("(self-test: the Build button will run the check-only path)")
        args.dry_run = True
        root.after(400, start)
    else:
        root.after(200, refresh)
    root.mainloop()
    return 0 if status["rc"] in (0, None) else status["rc"]
