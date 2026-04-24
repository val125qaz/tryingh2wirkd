# -*- coding: utf-8 -*-
"""
HY-World 2.0 -- Run GUI
Run AFTER install_hyworld2.py has finished.
Usage: python run_hyworld2_gui.py
No admin rights needed.
Compatible with Python 3.8 - 3.13
"""

import subprocess, sys, os, threading, queue, platform
import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox

IS_WIN     = platform.system() == "Windows"
ENV_NAME   = "hyworld2"
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO       = os.path.join(SCRIPT_DIR, "HY-World-2.0")

# ── Colours / fonts ───────────────────────────────────────────────────────────
BG     = "#0d0d1a"
PANEL  = "#14142a"
ACCENT = "#6d5af0"
A2     = "#9f87ff"
OK     = "#22c55e"
WARN   = "#f59e0b"
ERR    = "#ef4444"
TEXT   = "#e2e8f0"
MUTED  = "#475569"
FONT   = ("Consolas", 10)
FONTS  = ("Consolas", 9)

# ── Quality presets ───────────────────────────────────────────────────────────
PRESETS = {
    "fast":     dict(target_size=392, video_max_frames=6,
                     render_interp_per_pair=8,
                     disable_heads=["normal", "points"]),
    "balanced": dict(target_size=504, video_max_frames=10,
                     render_interp_per_pair=15,
                     disable_heads=["points"]),
    "best":     dict(target_size=672, video_max_frames=16,
                     render_interp_per_pair=20,
                     disable_heads=[]),
}

# ── Find conda ────────────────────────────────────────────────────────────────
def find_conda():
    import shutil as _sh
    home = os.path.expanduser("~")
    if IS_WIN:
        for c in [
            os.path.join(home, "miniconda3",  "Scripts", "conda.exe"),
            os.path.join(home, "Miniconda3",  "Scripts", "conda.exe"),
            os.path.join(home, "anaconda3",   "Scripts", "conda.exe"),
            os.path.join(home, "Anaconda3",   "Scripts", "conda.exe"),
            r"C:\ProgramData\miniconda3\Scripts\conda.exe",
            r"C:\ProgramData\Miniconda3\Scripts\conda.exe",
        ]:
            if os.path.isfile(c): return c
    else:
        for c in [
            os.path.join(home, "miniconda3", "bin", "conda"),
            os.path.join(home, "anaconda3",  "bin", "conda"),
            "/opt/miniconda3/bin/conda",
        ]:
            if os.path.isfile(c): return c
    return _sh.which("conda")


# ── App class -- does NOT subclass tk.Tk (fixes Python 3.13 recursion bug) ───
class RunApp:
    def __init__(self, root):
        self.root     = root
        self._running = False
        self._q       = queue.Queue()

        root.title("HY-World 2.0  --  Run")
        root.geometry("800x660")
        root.minsize(660, 540)
        root.configure(bg=BG)
        root.resizable(True, True)

        self._build()
        self._poll()
        self._check_ready()

    # ── Build UI ──────────────────────────────────────────────────────────────
    def _build(self):
        root = self.root

        # Header
        hdr = tk.Frame(root, bg=ACCENT, height=58)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr,
                 text="  HY-World 2.0  --  Photos / Video  >>  3D Fly-through Video",
                 font=("Segoe UI", 13, "bold"),
                 bg=ACCENT, fg="white").pack(side="left", padx=16)
        tk.Label(hdr, text="RTX 3070",
                 font=("Segoe UI", 9),
                 bg=ACCENT, fg="#c4b5fd").pack(side="right", padx=16)

        body = tk.Frame(root, bg=BG, padx=16, pady=12)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)

        # Input
        tk.Label(body, text="INPUT  --  select a photos folder  or  a video file",
                 font=("Segoe UI", 9, "bold"), bg=BG, fg=MUTED
                 ).grid(row=0, column=0, sticky="w", pady=(0, 3))
        inp_row = tk.Frame(body, bg=BG)
        inp_row.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        self._inp = tk.StringVar()
        tk.Entry(inp_row, textvariable=self._inp, font=FONTS,
                 bg="#1a1a30", fg=TEXT, insertbackground=TEXT,
                 relief="flat", bd=5).pack(side="left", fill="x", expand=True)
        tk.Button(inp_row, text="  Photos Folder",
                  font=FONTS, bg=ACCENT, fg="white",
                  activebackground=A2, activeforeground="white",
                  relief="flat", bd=0, padx=10, pady=4, cursor="hand2",
                  command=lambda: self._browse("folder")
                  ).pack(side="left", padx=(8, 0))
        tk.Button(inp_row, text="  Video File",
                  font=FONTS, bg="#4c1d95", fg="white",
                  activebackground="#6d28d9", activeforeground="white",
                  relief="flat", bd=0, padx=10, pady=4, cursor="hand2",
                  command=lambda: self._browse("file")
                  ).pack(side="left", padx=(6, 0))

        # Output
        tk.Label(body, text="OUTPUT FOLDER  --  where your video will be saved",
                 font=("Segoe UI", 9, "bold"), bg=BG, fg=MUTED
                 ).grid(row=2, column=0, sticky="w", pady=(0, 3))
        out_row = tk.Frame(body, bg=BG)
        out_row.grid(row=3, column=0, sticky="ew", pady=(0, 10))
        default_out = os.path.join(os.path.expanduser("~"), "HYWorld_outputs")
        self._out = tk.StringVar(value=default_out)
        tk.Entry(out_row, textvariable=self._out, font=FONTS,
                 bg="#1a1a30", fg=TEXT, insertbackground=TEXT,
                 relief="flat", bd=5).pack(side="left", fill="x", expand=True)
        tk.Button(out_row, text="  Browse",
                  font=FONTS, bg=ACCENT, fg="white",
                  relief="flat", bd=0, padx=10, pady=4, cursor="hand2",
                  command=lambda: self._browse("out")
                  ).pack(side="left", padx=(8, 0))

        # Quality
        qf = tk.Frame(body, bg=PANEL, pady=8)
        qf.grid(row=4, column=0, sticky="ew", pady=(0, 10))
        tk.Label(qf, text="  QUALITY:",
                 font=("Segoe UI", 9, "bold"),
                 bg=PANEL, fg=MUTED).pack(side="left", padx=(8, 4))
        self._quality = tk.StringVar(value="balanced")
        for val, lbl, tip, col in [
            ("fast",     "Fast",     "~4 GB VRAM  |  quickest",    WARN),
            ("balanced", "Balanced", "~6 GB VRAM  |  recommended", OK),
            ("best",     "Best",     "~7 GB VRAM  |  highest",     A2),
        ]:
            f2 = tk.Frame(qf, bg=PANEL)
            f2.pack(side="left", padx=6)
            tk.Radiobutton(f2, text=lbl,
                           variable=self._quality, value=val,
                           font=("Segoe UI", 10, "bold"),
                           bg=PANEL, fg=col,
                           selectcolor="#2a2a50",
                           activebackground=PANEL,
                           activeforeground=col).pack()
            tk.Label(f2, text=tip, font=("Consolas", 8),
                     bg=PANEL, fg=MUTED).pack()

        # FPS
        frow = tk.Frame(body, bg=BG)
        frow.grid(row=5, column=0, sticky="w", pady=(0, 8))
        tk.Label(frow, text="FPS  (video input only):",
                 font=("Segoe UI", 9, "bold"),
                 bg=BG, fg=MUTED).pack(side="left")
        self._fps = tk.IntVar(value=1)
        tk.Spinbox(frow, from_=1, to=30, textvariable=self._fps, width=4,
                   font=FONTS, bg="#1a1a30", fg=TEXT,
                   buttonbackground=PANEL, relief="flat"
                   ).pack(side="left", padx=8)

        # Banner
        self._banner_var = tk.StringVar(value="Checking environment...")
        self._banner = tk.Label(body, textvariable=self._banner_var,
                                font=("Segoe UI", 9, "bold"),
                                bg="#1a1a30", fg=WARN,
                                anchor="w", padx=8, pady=5)
        self._banner.grid(row=6, column=0, sticky="ew", pady=(0, 8))

        # Log
        tk.Label(body, text="LOG OUTPUT",
                 font=("Segoe UI", 8, "bold"),
                 bg=BG, fg=MUTED).grid(row=7, column=0, sticky="w")
        self._log = scrolledtext.ScrolledText(
            body, font=FONT, bg="#08080f", fg=TEXT,
            insertbackground=TEXT, relief="flat", bd=0,
            state="disabled", height=10)
        self._log.grid(row=8, column=0, sticky="nsew", pady=(4, 8))
        body.rowconfigure(8, weight=1)
        self._log.tag_config("ok",   foreground=OK)
        self._log.tag_config("err",  foreground=ERR)
        self._log.tag_config("warn", foreground=WARN)
        self._log.tag_config("step", foreground=A2,
                             font=("Consolas", 10, "bold"))
        self._log.tag_config("info", foreground=TEXT)
        self._log.tag_config("dim",  foreground=MUTED)

        # Bottom bar
        btns = tk.Frame(body, bg=BG)
        btns.grid(row=9, column=0, sticky="ew")
        self._btn = tk.Button(btns, text="  CONVERT TO VIDEO",
                              font=("Segoe UI", 12, "bold"),
                              bg=ACCENT, fg="white",
                              activebackground=A2, activeforeground="white",
                              relief="flat", bd=0, padx=24, pady=12,
                              cursor="hand2", command=self._run)
        self._btn.pack(side="left")

        # Launch HY-World's built-in Gradio web UI
        self._btn_web = tk.Button(btns, text="  Launch Web UI",
                              font=("Segoe UI", 11, "bold"),
                              bg="#059669", fg="white",
                              activebackground="#047857", activeforeground="white",
                              relief="flat", bd=0, padx=16, pady=12,
                              cursor="hand2", command=self._launch_webui)
        self._btn_web.pack(side="left", padx=(8, 0))

        self._stat = tk.StringVar(value="Ready")
        tk.Label(btns, textvariable=self._stat,
                 font=FONTS, bg=BG, fg=MUTED).pack(side="left", padx=16)

        sty = ttk.Style(root)
        sty.theme_use("clam")
        sty.configure("R.Horizontal.TProgressbar",
                      troughcolor="#1a1a30", background=ACCENT, thickness=6)
        self._prog = ttk.Progressbar(btns, style="R.Horizontal.TProgressbar",
                                     orient="horizontal",
                                     mode="indeterminate", length=120)
        # prog starts hidden, shown when running
        tk.Button(btns, text="Open Output Folder",
                  font=FONTS, bg=PANEL, fg=MUTED,
                  activebackground="#2a2a4a", activeforeground=TEXT,
                  relief="flat", bd=0, padx=12, pady=12,
                  cursor="hand2", command=self._open_out
                  ).pack(side="right")

    # ── Helpers ───────────────────────────────────────────────────────────────
    def _w(self, text, tag="info"):
        self._log.configure(state="normal")
        self._log.insert("end", text + "\n", tag)
        self._log.see("end")
        self._log.configure(state="disabled")

    def _check_ready(self):
        issues = []
        if not os.path.isdir(REPO):
            issues.append(f"Repo not found at: {REPO}")
        if not find_conda():
            issues.append("conda not found")
        if issues:
            self._banner_var.set(
                "  NOT READY -- Run install_hyworld2.py first!  |  " +
                "  |  ".join(issues))
            self._banner.configure(fg=ERR)
            self._btn.configure(state="disabled", bg=MUTED)
        else:
            self._banner_var.set(
                "  Ready  --  select input and click CONVERT TO VIDEO")
            self._banner.configure(fg=OK)

    def _browse(self, mode):
        if mode == "folder":
            d = filedialog.askdirectory(title="Select photos folder")
            if d: self._inp.set(d)
        elif mode == "file":
            f = filedialog.askopenfilename(
                title="Select video file",
                filetypes=[("Video files", "*.mp4 *.mov *.avi *.mkv *.MP4"),
                           ("All files", "*.*")])
            if f: self._inp.set(f)
        elif mode == "out":
            d = filedialog.askdirectory(title="Select output folder")
            if d: self._out.set(d)

    def _open_out(self):
        path = self._out.get().strip() or \
               os.path.join(os.path.expanduser("~"), "HYWorld_outputs")
        os.makedirs(path, exist_ok=True)
        if IS_WIN:
            os.startfile(path)
        else:
            subprocess.run(["xdg-open", path])

    def _launch_webui(self):
        """Launch HY-World's built-in Gradio web UI in the browser."""
        if self._running:
            messagebox.showwarning("Busy", "A conversion is already running.")
            return

        gradio_app = os.path.join(REPO, "hyworld2", "worldrecon", "gradio_app.py")
        if not os.path.isfile(gradio_app):
            messagebox.showerror("Not found",
                f"Gradio app not found at:\n{gradio_app}\n\n"
                "Make sure the installer completed successfully.")
            return

        conda = find_conda()
        if not conda:
            messagebox.showerror("Not found",
                "conda not found. Run install_hyworld2.py first.")
            return

        self._w("\n" + "=" * 50, "dim")
        self._w("  Launching HY-World Gradio Web UI...", "step")
        self._w("  The web UI will open at: http://localhost:7860", "info")
        self._w("  (or http://127.0.0.1:7860)", "info")
        self._w("  Keep this window open while using the web UI.", "warn")
        self._w("=" * 50, "dim")

        self._banner_var.set("  Web UI launching... open http://localhost:7860 in browser")
        self._banner.configure(fg=OK)
        self._stat.set("Web UI running")
        self._btn_web.configure(state="disabled", text="  Web UI Running", bg=MUTED)

        def _run_webui():
            try:
                # Write a launcher that patches flash_attn then starts gradio
                launcher = os.path.join(SCRIPT_DIR, "_hyworld2_webui_tmp.py")
                webui_lines = [
                    "# -*- coding: utf-8 -*-",
                    "import sys, os, types",
                    "# Patch flash_attn as optional",
                    "if 'flash_attn' not in sys.modules:",
                    "    _dummy = types.ModuleType('flash_attn')",
                    "    _dummy.flash_attn_func = None",
                    "    for _mod in ['flash_attn','flash_attn.flash_attn_interface',",
                    "                 'flash_attn.bert_padding','flash_attn.flash_attn_triton']:",
                    "        sys.modules[_mod] = _dummy",
                    f"sys.path.insert(0, {repr(REPO)})",
                    "# Auto-open browser",
                    "import webbrowser, threading",
                    "threading.Timer(4.0, lambda: webbrowser.open('http://127.0.0.1:7860')).start()",
                    "# Launch the gradio app",
                    f"exec(open({repr(gradio_app)}, encoding='utf-8').read())",
                ]
                with open(launcher, "w", encoding="utf-8") as f:
                    f.write("\n".join(webui_lines) + "\n")

                # Find env python
                info = subprocess.run(
                    [conda, "run", "-n", ENV_NAME, "--no-capture-output",
                     "python", "-c", "import sys; print(sys.executable)"],
                    capture_output=True, text=True, encoding="utf-8", errors="replace"
                )
                py_exe = info.stdout.strip().splitlines()[-1] if info.stdout.strip() else None

                if py_exe and os.path.isfile(py_exe):
                    cmd = [py_exe, launcher]
                else:
                    cmd = [conda, "run", "-n", ENV_NAME,
                           "--no-capture-output", "python", launcher]

                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True, encoding="utf-8", errors="replace",
                    cwd=REPO,
                )

                def _ro():
                    for ln in proc.stdout:
                        s = ln.rstrip()
                        if s: self._q.put(("log", s, "dim"))
                def _re():
                    for ln in proc.stderr:
                        s = ln.rstrip()
                        if s: self._q.put(("log", s, "warn"))

                t1 = threading.Thread(target=_ro, daemon=True)
                t2 = threading.Thread(target=_re, daemon=True)
                t1.start(); t2.start()
                t1.join();  t2.join()
                proc.wait()

            except Exception as e:
                self._q.put(("log", f"Web UI error: {e}", "err"))
            finally:
                try: os.remove(launcher)
                except Exception: pass
                self._q.put(("log", "Web UI stopped.", "warn"))
                self.root.after(0, lambda: self._btn_web.configure(
                    state="normal", text="  Launch Web UI", bg="#059669"))
                self.root.after(0, lambda: self._stat.set("Ready"))
                self.root.after(0, lambda: self._banner_var.set(
                    "  Ready  --  select input and click CONVERT TO VIDEO"))
                self.root.after(0, lambda: self._banner.configure(fg=OK))

        threading.Thread(target=_run_webui, daemon=True).start()

    # ── Queue poll ────────────────────────────────────────────────────────────
    def _poll(self):
        try:
            while True:
                m = self._q.get_nowait()
                if m[0] == "log":
                    self._w(m[1], m[2] if len(m) > 2 else "dim")
                elif m[0] == "done":
                    self._on_done(m[1] if len(m) > 1 else self._out.get())
                elif m[0] == "fail":
                    self._on_fail(m[1])
        except queue.Empty:
            pass
        self.root.after(80, self._poll)

    def _on_done(self, out_path):
        self._running = False
        self._prog.stop()
        self._prog.pack_forget()
        self._btn.configure(state="normal",
                            text="  CONVERT TO VIDEO", bg=ACCENT)
        self._stat.set("Done!")
        self._banner_var.set(f"  Done!  Video saved to: {out_path}")
        self._banner.configure(fg=OK)
        self._w(f"\nDone!  Saved to:\n  {out_path}", "ok")
        self._w("Look for:  rendered_rgb.mp4  inside the scene subfolder", "ok")
        messagebox.showinfo("Done!",
            f"Video created!\n\nSaved to:\n{out_path}\n\n"
            "Look for:  rendered_rgb.mp4")

    def _on_fail(self, msg):
        self._running = False
        self._prog.stop()
        self._prog.pack_forget()
        self._btn.configure(state="normal",
                            text="  CONVERT TO VIDEO", bg=ACCENT)
        self._stat.set("Failed")
        self._banner_var.set("  Failed -- see log below for full error details")
        self._banner.configure(fg=ERR)
        self._w("\n" + "=" * 50, "dim")
        self._w("FAILED -- Full error:", "err")
        for line in msg.splitlines():
            self._w(line, "err")
        self._w("=" * 50, "dim")
        if "memory" in msg.lower() or "cuda" in msg.lower() or "oom" in msg.lower():
            self._w("  Tip: switch to Fast quality and try again", "warn")
        if "ModuleNotFoundError" in msg or "ImportError" in msg:
            self._w("  Tip: a Python package is missing -- re-run the installer", "warn")
        if "no such file" in msg.lower() or "not found" in msg.lower():
            self._w("  Tip: check that the repo and model weights were installed correctly", "warn")
        # Show short version in popup
        short = msg.splitlines()[-1] if msg.strip() else msg
        messagebox.showerror("Failed",
            f"Conversion failed.\n\nSee the log for full details.\n\nLast line:\n{short}")

    # ── Run ───────────────────────────────────────────────────────────────────
    def _run(self):
        if self._running: return
        inp = self._inp.get().strip()
        out = self._out.get().strip()
        if not inp:
            messagebox.showwarning("No input",
                "Please select a photos folder or video file first.")
            return
        if not os.path.exists(inp):
            messagebox.showerror("Not found",
                f"Input path does not exist:\n{inp}")
            return
        if not out:
            out = os.path.join(os.path.expanduser("~"), "HYWorld_outputs")
        os.makedirs(out, exist_ok=True)

        self._running = True
        self._btn.configure(state="disabled", text="  Running...", bg=MUTED)
        self._stat.set("Running...")
        self._banner_var.set("  Converting... this takes several minutes")
        self._banner.configure(fg=WARN)
        self._prog.pack(side="left", padx=(0, 12))
        self._prog.start(12)

        self._w("\n" + "=" * 50, "dim")
        self._w("  Starting conversion", "step")
        self._w(f"  Input  : {inp}", "info")
        self._w(f"  Output : {out}", "info")
        self._w(f"  Quality: {self._quality.get().upper()}", "info")
        self._w(f"  FPS    : {self._fps.get()}", "info")
        self._w("=" * 50, "dim")

        threading.Thread(target=self._run_thread,
                         args=(inp, out), daemon=True).start()

    def _run_thread(self, inp, out):
        q = self._q
        conda = find_conda()
        if not conda:
            q.put(("fail",
                "conda not found.\n"
                "Run install_hyworld2.py first."))
            return
        if not os.path.isdir(REPO):
            q.put(("fail",
                f"HY-World-2.0 not found at:\n{REPO}\n"
                "Run install_hyworld2.py first."))
            return

        preset = PRESETS[self._quality.get()]
        fps    = self._fps.get()
        dh     = repr(preset["disable_heads"])

        # Step 1: patch hyworld to make flash_attn optional
        # (flash_attn failed to install, but HY-World works without it)
        patch_runner = os.path.join(SCRIPT_DIR, "_hyworld2_patch_tmp.py")
        patch_lines = [
            "# -*- coding: utf-8 -*-",
            "# Patch flash_attn as optional so HY-World works without it",
            "import sys",
            "import types",
            "if 'flash_attn' not in sys.modules:",
            "    dummy = types.ModuleType('flash_attn')",
            "    dummy.flash_attn_func = None",
            "    sys.modules['flash_attn'] = dummy",
            "    sys.modules['flash_attn.flash_attn_interface'] = dummy",
        ]

        # Write main runner script
        runner = os.path.join(SCRIPT_DIR, "_hyworld2_run_tmp.py")
        lines  = [
            "# -*- coding: utf-8 -*-",
            "import sys, os, types",
            "# Patch flash_attn as optional",
            "if 'flash_attn' not in sys.modules:",
            "    _dummy = types.ModuleType('flash_attn')",
            "    _dummy.flash_attn_func = None",
            "    for _mod in ['flash_attn','flash_attn.flash_attn_interface',",
            "                 'flash_attn.bert_padding','flash_attn.flash_attn_triton']:",
            "        sys.modules[_mod] = _dummy",
            f"sys.path.insert(0, {repr(REPO)})",
            "from hyworld2.worldrecon.pipeline import WorldMirrorPipeline",
            "print('Loading model...')",
            "pipeline = WorldMirrorPipeline.from_pretrained(",
            "    'tencent/HY-World-2.0',",
            "    enable_bf16=True,",
            f"    disable_heads={dh},",
            ")",
            "print('Running reconstruction...')",
            "pipeline(",
            f"    {repr(inp)},",
            f"    output_path={repr(out)},",
            f"    fps={fps},",
            f"    target_size={preset['target_size']},",
            f"    video_max_frames={preset['video_max_frames']},",
            "    save_rendered=True,",
            f"    render_interp_per_pair={preset['render_interp_per_pair']},",
            "    render_depth=False,",
            "    save_gs=True,",
            "    save_depth=True,",
            "    save_normal=False,",
            "    save_points=False,",
            ")",
            f"print('Done! Video saved to: ' + {repr(out)})",
        ]
        with open(runner, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

        try:
            # Run python script directly (not via conda run) to get clean output
            # First find the python executable inside the conda env
            conda_info = subprocess.run(
                [conda, "run", "-n", ENV_NAME, "--no-capture-output",
                 "python", "-c", "import sys; print(sys.executable)"],
                capture_output=True, text=True, encoding="utf-8", errors="replace"
            )
            py_exe = conda_info.stdout.strip().splitlines()[-1] if conda_info.stdout.strip() else None

            if py_exe and os.path.isfile(py_exe):
                # Run directly with the env's python -- best stderr capture
                cmd = [py_exe, runner]
            else:
                # Fallback to conda run
                cmd = [conda, "run", "-n", ENV_NAME,
                       "--no-capture-output", "python", runner]

            q.put(("log", f"Running: {' '.join(cmd[:3])} ...", "info"))

            all_output = []
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,   # capture stderr separately
                text=True,
                encoding="utf-8",
                errors="replace",
                cwd=SCRIPT_DIR,
            )

            # Stream stdout live
            def _read_stdout():
                for line in proc.stdout:
                    s = line.rstrip()
                    if s:
                        all_output.append(s)
                        q.put(("log", s, "dim"))

            # Stream stderr live (shown in orange)
            def _read_stderr():
                for line in proc.stderr:
                    s = line.rstrip()
                    if s:
                        all_output.append(s)
                        q.put(("log", s, "warn"))

            t1 = threading.Thread(target=_read_stdout, daemon=True)
            t2 = threading.Thread(target=_read_stderr, daemon=True)
            t1.start(); t2.start()
            t1.join();  t2.join()
            proc.wait()

            if proc.returncode != 0:
                # Build a useful error message from the last lines of output
                last_lines = "\n".join(all_output[-25:]) if all_output else "(no output)"
                raise RuntimeError(
                    f"Process failed (exit code {proc.returncode})\n\n"
                    f"Last output:\n{last_lines}"
                )
            q.put(("done", out))

        except Exception as e:
            q.put(("fail", str(e)))
        finally:
            try: os.remove(runner)
            except Exception: pass


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    app  = RunApp(root)
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    root.mainloop()
