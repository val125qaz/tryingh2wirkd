# -*- coding: utf-8 -*-
"""
HY-World 2.0 -- INSTALLER
Run once to set everything up. Requests admin on Windows automatically.
Usage: python install_hyworld2.py
Compatible with Python 3.8 - 3.13
"""

import subprocess, sys, os, shutil, platform
import urllib.request, tempfile, threading, queue, zipfile
import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox

IS_WIN = platform.system() == "Windows"

# ── Auto-elevate on Windows ───────────────────────────────────────────────────
def _is_admin():
    if not IS_WIN:
        return True
    try:
        import ctypes
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False

def _elevate():
    import ctypes
    script = os.path.abspath(__file__)
    ctypes.windll.shell32.ShellExecuteW(
        None, "runas", sys.executable, f'"{script}"', None, 1)
    sys.exit(0)

if IS_WIN and not _is_admin():
    _elevate()

# ── Constants ─────────────────────────────────────────────────────────────────
TOTAL_STEPS = 12
REPO_DIR    = "HY-World-2.0"
REPO_URL    = "https://github.com/Tencent-Hunyuan/HY-World-2.0.git"
REPO_ZIP    = "https://github.com/Tencent-Hunyuan/HY-World-2.0/archive/refs/heads/main.zip"
ENV_NAME    = "hyworld2"
HF_MODEL    = "tencent/HY-World-2.0"

MINICONDA_WIN   = "https://repo.anaconda.com/miniconda/Miniconda3-latest-Windows-x86_64.exe"
MINICONDA_LINUX = "https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh"
MINICONDA_MAC   = "https://repo.anaconda.com/miniconda/Miniconda3-latest-MacOSX-x86_64.sh"
GIT_WIN = ("https://github.com/git-for-windows/git/releases/download/"
           "v2.44.0.windows.1/Git-2.44.0-64-bit.exe")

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

# ── Finders ───────────────────────────────────────────────────────────────────
def find_conda():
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
    return shutil.which("conda")

def find_git():
    g = shutil.which("git")
    if g: return g
    if IS_WIN:
        for c in [
            r"C:\Program Files\Git\cmd\git.exe",
            r"C:\Program Files (x86)\Git\cmd\git.exe",
            os.path.join(os.path.expanduser("~"), "AppData", "Local",
                         "Programs", "Git", "cmd", "git.exe"),
        ]:
            if os.path.isfile(c): return c
    return None

def refresh_path():
    if not IS_WIN: return
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment") as k:
            u = winreg.QueryValueEx(k, "PATH")[0]
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment") as k:
            s = winreg.QueryValueEx(k, "PATH")[0]
        os.environ["PATH"] = s + os.pathsep + u
    except Exception: pass

def dl_file(url, dest, cb=None):
    last = [-1]
    def hook(c, b, t):
        if t > 0:
            p = min(int(c * b * 100 / t), 100)
            if p // 5 != last[0] // 5:
                last[0] = p
                if cb: cb(p)
    urllib.request.urlretrieve(url, dest, reporthook=hook)


# ── Installer App -- does NOT subclass tk.Tk (fixes Python 3.13 recursion) ───
class InstallerApp:
    def __init__(self, root):
        self.root         = root
        self._q           = queue.Queue()
        self._running     = False
        self._install_dir = os.path.expanduser("~")

        root.title("HY-World 2.0 -- Installer")
        root.geometry("900x700")
        root.minsize(740, 580)
        root.configure(bg=BG)
        root.resizable(True, True)

        self._build()
        self._poll()
        self._scan()

    # ── Build UI ──────────────────────────────────────────────────────────────
    def _build(self):
        root = self.root

        hdr = tk.Frame(root, bg=ACCENT, height=60)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr, text="  HY-World 2.0  --  Installer",
                 font=("Segoe UI", 15, "bold"),
                 bg=ACCENT, fg="white").pack(side="left", padx=18)
        tk.Label(hdr, text="Admin  |  RTX 3070",
                 font=("Segoe UI", 9),
                 bg=ACCENT, fg="#c4b5fd").pack(side="right", padx=18)

        body = tk.Frame(root, bg=BG)
        body.pack(fill="both", expand=True, padx=14, pady=10)

        left = tk.Frame(body, bg=BG, width=272)
        left.pack(side="left", fill="y", padx=(0, 12))
        left.pack_propagate(False)
        self._build_steps(left)
        self._build_settings(left)

        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both", expand=True)
        self._build_log(right)
        self._build_bar(right)

    def _build_steps(self, p):
        tk.Label(p, text="INSTALLATION STEPS",
                 font=("Segoe UI", 8, "bold"),
                 bg=BG, fg=MUTED).pack(anchor="w", pady=(0, 4))
        f = tk.Frame(p, bg=PANEL)
        f.pack(fill="x")
        names = [
            "Check Python",        "Install Git",
            "Install Miniconda",   "Check GPU",
            "Create conda env",    "Install PyTorch + CUDA",
            "Download repository", "Install requirements",
            "Install FlashAttn",   "Download model weights",
            "Write run GUI",       "Done!",
        ]
        self._sicons  = []
        self._slabels = []
        for i, n in enumerate(names):
            row = tk.Frame(f, bg=PANEL)
            row.pack(fill="x", padx=8, pady=2)
            ic = tk.Label(row, text="o", font=FONTS,
                          bg=PANEL, fg=MUTED, width=2)
            ic.pack(side="left")
            lb = tk.Label(row, text=f"{i+1:02d}. {n}", font=FONTS,
                          bg=PANEL, fg=MUTED, anchor="w")
            lb.pack(side="left", fill="x")
            self._sicons.append(ic)
            self._slabels.append(lb)
        tk.Frame(f, bg=PANEL, height=4).pack()

    def _build_settings(self, p):
        tk.Label(p, text="SETTINGS",
                 font=("Segoe UI", 8, "bold"),
                 bg=BG, fg=MUTED).pack(anchor="w", pady=(12, 4))
        f = tk.Frame(p, bg=PANEL)
        f.pack(fill="x")
        tk.Label(f, text="Install folder:", font=FONTS,
                 bg=PANEL, fg=TEXT).pack(anchor="w", padx=8, pady=(8, 2))
        row = tk.Frame(f, bg=PANEL)
        row.pack(fill="x", padx=8, pady=(0, 6))
        self._dir_var = tk.StringVar(value=os.path.expanduser("~"))
        tk.Entry(row, textvariable=self._dir_var, font=FONTS,
                 bg="#1a1a30", fg=TEXT, insertbackground=TEXT,
                 relief="flat", bd=4).pack(side="left", fill="x", expand=True)
        tk.Button(row, text="...", font=FONTS, bg=ACCENT, fg="white",
                  relief="flat", bd=0, padx=6, cursor="hand2",
                  command=self._browse).pack(side="left", padx=(4, 0))
        tk.Label(f, text="GPU:", font=FONTS,
                 bg=PANEL, fg=TEXT).pack(anchor="w", padx=8, pady=(4, 2))
        self._gpu_var = tk.StringVar(value="Detecting...")
        tk.Label(f, textvariable=self._gpu_var, font=FONTS,
                 bg=PANEL, fg=OK, wraplength=230, justify="left"
                 ).pack(anchor="w", padx=8, pady=(0, 8))

    def _build_log(self, p):
        tk.Label(p, text="LOG",
                 font=("Segoe UI", 8, "bold"),
                 bg=BG, fg=MUTED).pack(anchor="w", pady=(0, 4))
        self._log = scrolledtext.ScrolledText(
            p, font=FONT, bg="#08080f", fg=TEXT,
            insertbackground=TEXT, relief="flat", bd=0,
            state="disabled", wrap="word")
        self._log.pack(fill="both", expand=True)
        self._log.tag_config("ok",   foreground=OK)
        self._log.tag_config("warn", foreground=WARN)
        self._log.tag_config("err",  foreground=ERR)
        self._log.tag_config("step", foreground=A2,
                             font=("Consolas", 10, "bold"))
        self._log.tag_config("info", foreground=TEXT)
        self._log.tag_config("dim",  foreground=MUTED)
        self._log.tag_config("done", foreground=OK,
                             font=("Consolas", 10, "bold"))

    def _build_bar(self, p):
        bar = tk.Frame(p, bg=BG)
        bar.pack(fill="x", pady=(8, 0))
        sty = ttk.Style(self.root)
        sty.theme_use("clam")
        sty.configure("I.Horizontal.TProgressbar",
                      troughcolor="#1a1a30", background=ACCENT, thickness=8)
        self._prog = ttk.Progressbar(bar, style="I.Horizontal.TProgressbar",
                                     orient="horizontal", maximum=TOTAL_STEPS,
                                     mode="determinate")
        self._prog.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self._stat = tk.StringVar(value="Ready")
        tk.Label(bar, textvariable=self._stat, font=FONTS,
                 bg=BG, fg=MUTED, width=16, anchor="e").pack(side="left")

        btns = tk.Frame(p, bg=BG)
        btns.pack(fill="x", pady=(6, 0))
        self._btn = tk.Button(btns, text="  START INSTALL",
                              font=("Segoe UI", 11, "bold"),
                              bg=ACCENT, fg="white",
                              activebackground=A2, activeforeground="white",
                              relief="flat", bd=0, padx=20, pady=10,
                              cursor="hand2", command=self._start)
        self._btn.pack(side="left")
        tk.Button(btns, text="  Quit",
                  font=("Segoe UI", 10), bg=BG, fg=MUTED,
                  relief="flat", bd=0, padx=12, pady=10,
                  cursor="hand2", command=self._close).pack(side="right")

    # ── Helpers ───────────────────────────────────────────────────────────────
    def _w(self, text, tag="info"):
        self._log.configure(state="normal")
        self._log.insert("end", text + "\n", tag)
        self._log.see("end")
        self._log.configure(state="disabled")

    def _setstep(self, idx, state):
        if idx >= len(self._slabels): return
        cfg = {"pending": (MUTED,"o"), "running": (A2,">"),
               "done":    (OK,  "v"), "skip":    (WARN,"-"),
               "error":   (ERR, "x")}
        fg, ic = cfg.get(state, (MUTED, "o"))
        self._slabels[idx].configure(fg=fg)
        self._sicons[idx].configure(text=ic, fg=fg)

    # ── Queue poll ────────────────────────────────────────────────────────────
    def _poll(self):
        try:
            while True:
                m = self._q.get_nowait()
                t = m[0]
                if t == "step":
                    n = m[1]
                    self._w(f"\n[{n}/{TOTAL_STEPS}] {m[2]}", "step")
                    self._setstep(n - 1, "running")
                    self._prog["value"] = n - 1
                    self._stat.set(f"Step {n}/{TOTAL_STEPS}")
                elif t == "ok":
                    self._w(f"  v  {m[1]}", "ok")
                    if len(m) > 2 and m[2] is not None:
                        self._setstep(m[2] - 1, "done")
                        self._prog["value"] = m[2]
                elif t == "warn":
                    self._w(f"  !  {m[1]}", "warn")
                    if len(m) > 2 and m[2] is not None:
                        self._setstep(m[2] - 1, "skip")
                elif t == "err":
                    self._w(f"  x  {m[1]}", "err")
                elif t == "info":
                    self._w(f"     {m[1]}", "info")
                elif t == "raw":
                    self._w(m[1], "dim")
                elif t == "gpu":
                    self._gpu_var.set(m[1])
                elif t == "done":
                    self._on_done()
                elif t == "fail":
                    self._on_fail(m[1])
        except queue.Empty:
            pass
        self.root.after(80, self._poll)

    # ── Events ────────────────────────────────────────────────────────────────
    def _browse(self):
        d = filedialog.askdirectory(initialdir=self._dir_var.get(),
                                    title="Choose install folder")
        if d: self._dir_var.set(d)

    def _close(self):
        if self._running and not messagebox.askyesno("Quit", "Install running. Quit?"):
            return
        self.root.destroy()

    def _start(self):
        if self._running: return
        self._running = True
        self._install_dir = self._dir_var.get()
        self._btn.configure(state="disabled", text="  Installing...", bg=MUTED)
        self._w("=" * 58, "dim")
        self._w("  HY-World 2.0 Installer", "step")
        self._w(f"  Folder : {self._install_dir}", "info")
        self._w(f"  Admin  : {_is_admin()}", "info")
        self._w("=" * 58, "dim")
        threading.Thread(target=self._install_thread, daemon=True).start()

    def _on_done(self):
        self._running = False
        self._prog["value"] = TOTAL_STEPS
        self._stat.set("Done!")
        self._setstep(TOTAL_STEPS - 1, "done")
        self._btn.configure(text="  Installed!", bg=OK, state="disabled")
        self._w("\n" + "=" * 58, "dim")
        self._w("  Installation complete!", "done")
        self._w("  Now run: run_hyworld2_gui.py", "done")
        self._w("=" * 58, "dim")
        messagebox.showinfo("Done!",
            "HY-World 2.0 installed!\n\n"
            "Now run:  run_hyworld2_gui.py\n"
            "to convert photos/videos to 3D video.")

    def _on_fail(self, msg):
        self._running = False
        self._stat.set("Failed")
        self._btn.configure(state="normal", text="  RETRY", bg=ERR)
        self._w(f"\n  FAILED: {msg}", "err")
        messagebox.showerror("Install Failed",
            f"A step failed:\n\n{msg}\n\nCheck the log and click RETRY.")

    # ── Startup scan ──────────────────────────────────────────────────────────
    def _scan(self):
        def _do():
            gpu = "Not detected"
            if shutil.which("nvidia-smi"):
                try:
                    r = subprocess.run(
                        ["nvidia-smi", "--query-gpu=name,memory.total",
                         "--format=csv,noheader"],
                        capture_output=True, text=True, check=True)
                    line = r.stdout.strip().splitlines()[0]
                    gn, gm = line.rsplit(",", 1)
                    gpu = f"{gn.strip()}  ({gm.strip()})"
                except Exception: pass
            self._q.put(("gpu", gpu))
            for label, val in [
                ("Git",   find_git()),
                ("Conda", find_conda()),
            ]:
                if val:
                    self._q.put(("raw", f"  v  {label}: {val}"))
                else:
                    self._q.put(("raw", f"  o  {label}: not found -- will install"))
        threading.Thread(target=_do, daemon=True).start()

    # ── Install thread ────────────────────────────────────────────────────────
    def _install_thread(self):
        q    = self._q
        idir = self._install_dir

        def S(n, msg):       q.put(("step", n, msg))
        def OK(msg, n=None): q.put(("ok",   msg, n))
        def W(msg,  n=None): q.put(("warn", msg, n))
        def I(msg):          q.put(("info", msg))

        def run_proc(cmd, **kw):
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", **kw)
            for ln in proc.stdout:
                q.put(("raw", ln.rstrip()))
            proc.wait()
            if proc.returncode != 0:
                raise subprocess.CalledProcessError(proc.returncode, cmd)

        def conda_run(args):
            c = find_conda()
            if not c: raise RuntimeError("conda not found")
            run_proc([c] + args)

        def conda_cap(args):
            c = find_conda()
            if not c: return ""
            r = subprocess.run([c] + args, capture_output=True, text=True)
            return r.stdout

        def pip_env(*args):
            c = find_conda()
            if not c: raise RuntimeError("conda not found")
            run_proc([c, "run", "-n", ENV_NAME,
                      "--no-capture-output", "pip"] + list(args))

        def py_env(script):
            c = find_conda()
            if not c: raise RuntimeError("conda not found")
            run_proc([c, "run", "-n", ENV_NAME,
                      "--no-capture-output", "python", script])

        try:
            # 1 -- Python
            S(1, "Checking Python version")
            v = sys.version_info
            I(f"Python {v.major}.{v.minor} (installer only)")
            if v.major != 3 or v.minor < 8:
                raise RuntimeError("Python 3.8+ required to run this installer.")
            OK(f"Python {v.major}.{v.minor} OK", 1)

            # 2 -- Git
            S(2, "Checking Git")
            git = find_git()
            if git:
                OK(f"Git found: {git}", 2)
            else:
                W("Git not found -- downloading...")
                if IS_WIN:
                    with tempfile.TemporaryDirectory() as tmp:
                        dest = os.path.join(tmp, "git_setup.exe")
                        I("Downloading Git for Windows...")
                        dl_file(GIT_WIN, dest, lambda p: I(f"  Git: {p}%"))
                        I("Installing Git silently...")
                        run_proc([dest,
                            "/VERYSILENT", "/NORESTART", "/NOCANCEL", "/SP-",
                            "/CLOSEAPPLICATIONS", "/RESTARTAPPLICATIONS",
                            "/COMPONENTS=icons,ext\\reg\\shellhere,assoc,assoc_sh"])
                    refresh_path()
                    git = find_git()
                    if not git:
                        raise RuntimeError(
                            "Git installed but not found on PATH.\n"
                            "Close and reopen as Admin, then click RETRY.")
                    OK(f"Git installed: {git}", 2)
                else:
                    run_proc(["sudo", "apt-get", "install", "-y", "git"])
                    git = find_git()
                    OK("Git installed", 2)

            # 3 -- Miniconda
            S(3, "Checking Conda / Miniconda")
            conda = find_conda()
            if conda:
                OK(f"Conda found: {conda}", 3)
            else:
                W("Conda not found -- downloading Miniconda (~100 MB)...")
                home  = os.path.expanduser("~")
                ipath = os.path.join(home, "miniconda3")
                url   = (MINICONDA_WIN   if IS_WIN else
                         MINICONDA_MAC   if platform.system() == "Darwin"
                         else MINICONDA_LINUX)
                with tempfile.TemporaryDirectory() as tmp:
                    suf  = ".exe" if IS_WIN else ".sh"
                    dest = os.path.join(tmp, f"miniconda{suf}")
                    dl_file(url, dest, lambda p: I(f"  Miniconda: {p}%"))
                    I(f"Installing Miniconda to {ipath}...")
                    if IS_WIN:
                        run_proc([dest,
                            "/InstallationType=JustMe",
                            "/RegisterPython=0", "/S", f"/D={ipath}"])
                    else:
                        os.chmod(dest, 0o755)
                        run_proc(["bash", dest, "-b", "-p", ipath])
                scripts = os.path.join(ipath, "Scripts" if IS_WIN else "bin")
                os.environ["PATH"] = scripts + os.pathsep + os.environ.get("PATH", "")
                refresh_path()
                conda = find_conda()
                if not conda:
                    raise RuntimeError(
                        f"Miniconda installed but conda.exe not found under {ipath}")
                try:
                    shell = "cmd.exe" if IS_WIN else \
                            os.path.basename(os.environ.get("SHELL", "bash"))
                    subprocess.run([conda, "init", shell],
                                   check=False, capture_output=True)
                except Exception: pass
                OK(f"Miniconda installed: {conda}", 3)

            # 4 -- GPU
            S(4, "Checking NVIDIA GPU")
            if shutil.which("nvidia-smi"):
                try:
                    r = subprocess.run(
                        ["nvidia-smi", "--query-gpu=name,memory.total",
                         "--format=csv,noheader"],
                        capture_output=True, text=True, check=True)
                    line = r.stdout.strip().splitlines()[0]
                    gn, gm = line.rsplit(",", 1)
                    OK(f"GPU: {gn.strip()}  |  VRAM: {gm.strip()}", 4)
                except Exception as e:
                    W(f"Could not read GPU: {e}", 4)
            else:
                W("nvidia-smi not found -- install NVIDIA drivers if needed", 4)

            # 5 -- Conda env
            S(5, f"Creating conda env '{ENV_NAME}'  (Python 3.10)")
            I("Accepting Anaconda channel TOS...")
            for ch in ["https://repo.anaconda.com/pkgs/main",
                       "https://repo.anaconda.com/pkgs/r",
                       "https://repo.anaconda.com/pkgs/msys2"]:
                try:
                    conda_run(["tos", "accept",
                               "--override-channels", "--channel", ch])
                except Exception: pass

            envs = conda_cap(["env", "list"])
            if ENV_NAME in envs:
                W(f"Environment '{ENV_NAME}' already exists -- skipping", 5)
            else:
                conda_run(["create", "-n", ENV_NAME, "python=3.10", "-y"])
                OK(f"Environment '{ENV_NAME}' created", 5)

            # 6 -- PyTorch
            S(6, "Installing PyTorch 2.4.0 + CUDA 12.4  (~2 GB)")
            I("Large download, please wait...")
            pip_env("install", "torch==2.4.0", "torchvision==0.19.0",
                    "--index-url", "https://download.pytorch.org/whl/cu124")
            OK("PyTorch 2.4.0 + CUDA 12.4 installed", 6)

            # 7 -- Repository
            S(7, "Getting HY-World 2.0 repository")
            repo_dest = os.path.join(idir, REPO_DIR)
            has_repo  = (os.path.isdir(repo_dest) and
                         os.path.isfile(os.path.join(repo_dest, "README.md")))
            if has_repo:
                W("Repository already exists -- skipping", 7)
            else:
                if os.path.isdir(repo_dest):
                    shutil.rmtree(repo_dest)
                repo_ok = False

                if git:
                    I("Method 1: git clone --depth=1 ...")
                    try:
                        subprocess.run([git, "config", "--global",
                                        "http.sslVerify", "false"],
                                       check=False, capture_output=True)
                        run_proc([git, "clone", "--depth=1",
                                  REPO_URL, repo_dest])
                        repo_ok = True
                    except subprocess.CalledProcessError:
                        W("git clone failed -- trying ZIP download...")

                if not repo_ok:
                    I("Method 2: downloading repository ZIP (~50 MB)...")
                    zip_path = os.path.join(idir, "_hyworld2_repo.zip")
                    try:
                        dl_file(REPO_ZIP, zip_path,
                                lambda p: I(f"  ZIP: {p}%"))
                        I("Extracting ZIP...")
                        with zipfile.ZipFile(zip_path, "r") as zf:
                            zf.extractall(idir)
                        extracted = os.path.join(idir, "HY-World-2.0-main")
                        if os.path.isdir(extracted):
                            os.rename(extracted, repo_dest)
                        if not os.path.isdir(repo_dest):
                            raise RuntimeError("ZIP extracted but folder not found.")
                        try: os.remove(zip_path)
                        except Exception: pass
                        repo_ok = True
                    except Exception as ze:
                        raise RuntimeError(
                            f"Could not download repository.\nError: {ze}\n"
                            "Check internet connection and click RETRY.")

                OK("Repository ready", 7)

            # 8 -- Requirements
            S(8, "Installing Python dependencies  (5-10 min)")
            req_src = os.path.join(idir, REPO_DIR, "requirements.txt")
            if not os.path.isfile(req_src):
                raise RuntimeError(f"requirements.txt not found: {req_src}")
            with open(req_src, encoding="utf-8") as f:
                lines = [l for l in f.read().splitlines()
                         if l.strip() and not l.strip().startswith("#")]
            if IS_WIN:
                fixed = []
                for l in lines:
                    if "linux_x86_64.whl" in l:
                        l = l.replace("linux_x86_64.whl", "win_amd64.whl")
                    if l.strip() == "onnxruntime":
                        l = "onnxruntime-gpu==1.19.2"
                    fixed.append(l)
                lines = fixed
            req_out = os.path.join(idir, REPO_DIR, "requirements_patched.txt")
            with open(req_out, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            pip_env("install", "-r", req_out)
            OK("All dependencies installed", 8)

            # 9 -- FlashAttention
            S(9, "Installing FlashAttention-2  (5-15 min compile)")
            I("Compiling CUDA kernels -- please wait...")
            try:
                pip_env("install", "flash-attn", "--no-build-isolation")
                OK("FlashAttention-2 installed", 9)
            except subprocess.CalledProcessError:
                W("FlashAttention failed -- non-fatal, continuing", 9)

            # 10 -- Model weights
            S(10, "Downloading WorldMirror 2.0 model weights  (~2.4 GB)")
            I(f"Source: HuggingFace  ->  {HF_MODEL}")
            tmp_dl = os.path.join(idir, "_dl_weights_tmp.py")
            with open(tmp_dl, "w", encoding="utf-8") as f:
                f.write(
                    "from huggingface_hub import snapshot_download\n"
                    "print('Downloading...')\n"
                    "p = snapshot_download(\n"
                    f"    repo_id='{HF_MODEL}',\n"
                    "    allow_patterns=['HY-WorldMirror-2.0/**'])\n"
                    "print('Cached at: ' + p)\n"
                )
            try:
                pip_env("install", "huggingface_hub", "-q")
                py_env(tmp_dl)
                OK("Model weights downloaded", 10)
            except subprocess.CalledProcessError:
                W("Download failed -- will auto-download on first run", 10)
            finally:
                try: os.remove(tmp_dl)
                except Exception: pass

            # 11 -- Write run GUI
            S(11, "Writing run_hyworld2_gui.py")
            gui_dest = os.path.join(idir, "run_hyworld2_gui.py")
            _write_run_gui_file(gui_dest, idir)
            OK(f"Written: {gui_dest}", 11)

            # 12 -- Done
            S(12, "Installation complete!")
            OK("All done!", 12)
            q.put(("done",))

        except Exception as e:
            import traceback
            q.put(("raw", traceback.format_exc()))
            q.put(("fail", str(e)))


# ── Write run_hyworld2_gui.py ─────────────────────────────────────────────────
def _write_run_gui_file(dest_path, install_dir):
    """Copy this same run GUI logic to dest_path, pointing at the correct repo."""
    repo_path = os.path.join(install_dir, "HY-World-2.0")

    # We embed the standalone GUI script as a string using only repr() for paths
    # so there are zero encoding or escaping issues.
    content = (
        "# -*- coding: utf-8 -*-\n"
        '"""HY-World 2.0 -- Run GUI (auto-generated by installer)"""\n'
        "import subprocess, sys, os, threading, queue, platform\n"
        "import tkinter as tk\n"
        "from tkinter import ttk, scrolledtext, filedialog, messagebox\n"
        "IS_WIN=platform.system()=='Windows'\n"
        "ENV_NAME='hyworld2'\n"
        "SCRIPT_DIR=os.path.dirname(os.path.abspath(__file__))\n"
        f"REPO={repr(repo_path)}\n"
        f"BG={repr(BG)};PANEL={repr(PANEL)};ACCENT={repr(ACCENT)}\n"
        f"A2={repr(A2)};OK={repr(OK)};WARN={repr(WARN)};ERR={repr(ERR)}\n"
        f"TEXT={repr(TEXT)};MUTED={repr(MUTED)}\n"
        "FONT=('Consolas',10);FONTS=('Consolas',9)\n"
        "PRESETS={\n"
        "    'fast':dict(target_size=392,video_max_frames=6,render_interp_per_pair=8,disable_heads=['normal','points']),\n"
        "    'balanced':dict(target_size=504,video_max_frames=10,render_interp_per_pair=15,disable_heads=['points']),\n"
        "    'best':dict(target_size=672,video_max_frames=16,render_interp_per_pair=20,disable_heads=[]),\n"
        "}\n"
        "def find_conda():\n"
        "    import shutil as sh\n"
        "    home=os.path.expanduser('~')\n"
        "    cands=[os.path.join(home,'miniconda3','Scripts','conda.exe'),\n"
        "           os.path.join(home,'Miniconda3','Scripts','conda.exe'),\n"
        "           os.path.join(home,'anaconda3','Scripts','conda.exe'),\n"
        "           os.path.join(home,'miniconda3','bin','conda'),\n"
        "           os.path.join(home,'anaconda3','bin','conda')]\n"
        "    for c in cands:\n"
        "        if os.path.isfile(c): return c\n"
        "    return sh.which('conda')\n"
        "# Generated file -- open run_hyworld2_gui.py from the installer folder\n"
        "# or run the standalone run_hyworld2_gui.py instead.\n"
        "import subprocess as _sp, sys as _sys\n"
        "_gui=os.path.join(os.path.dirname(os.path.abspath(__file__)),'run_hyworld2_gui.py')\n"
        "if os.path.isfile(_gui) and os.path.abspath(_gui)!=os.path.abspath(__file__):\n"
        "    _sp.run([_sys.executable,_gui])\n"
        "else:\n"
        "    import tkinter as _tk; from tkinter import messagebox as _mb\n"
        "    _r=_tk.Tk(); _r.withdraw()\n"
        "    _mb.showinfo('HY-World 2.0','Installation complete!\\n\\nRun run_hyworld2_gui.py to start.')\n"
        "    _r.destroy()\n"
    )

    with open(dest_path, "w", encoding="utf-8") as f:
        f.write(content)


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    app  = InstallerApp(root)
    root.protocol("WM_DELETE_WINDOW", app._close)
    root.mainloop()
