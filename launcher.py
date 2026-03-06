"""
Lanceur du Robot de Trading Pédagogique

Fenêtre de contrôle (tkinter) + icône dans la barre des tâches (pystray).

- Fenêtre principale : statut, logs temps réel, boutons, paramètres
- Icône tray : pour minimiser discrètement
- Fermer la fenêtre = réduire dans le tray (le serveur continue)
- Quitter depuis le tray ou le bouton = arrêt propre

Lancement : double-clic sur start.bat  ou  double-clic sur "Robot Trading" (bureau)
"""

import os
import sys
import queue
import subprocess
import threading
import time
import webbrowser
import winreg
import tkinter as tk
from tkinter import scrolledtext, messagebox
from pathlib import Path

import httpx
import pystray
from PIL import Image, ImageDraw, ImageFont

# ─── Configuration ─────────────────────────────────────────────────────────────

PORT        = 8000
BASE_URL    = f"http://localhost:{PORT}"
HEALTH_URL  = f"{BASE_URL}/api/strategies"
APP_NAME    = "RobotTrading"
APP_TITLE   = "Robot de Trading Pédagogique"
PROJECT_DIR = Path(__file__).parent.resolve()
LOG_FILE    = PROJECT_DIR / "launcher_errors.log"

# File partagée pour les messages de log (thread-safe)
_log_queue: queue.Queue = queue.Queue(maxsize=1000)

# ─── Thème sombre ──────────────────────────────────────────────────────────────

BG       = "#0d1117"
BG_CARD  = "#161b22"
BG_INPUT = "#21262d"
BORDER   = "#30363d"
TEXT     = "#c9d1d9"
TEXT_SEC = "#8b949e"
GREEN    = "#2ea043"
GREEN_LT = "#56d364"
RED      = "#b91c1c"
RED_LT   = "#f85149"
ORANGE   = "#9e6a03"
ORANGE_LT= "#e3b341"
ACCENT   = "#58a6ff"


# ─── Icônes tray ───────────────────────────────────────────────────────────────

def _make_icon(color: str, size: int = 64) -> Image.Image:
    """Génère une icône circulaire colorée pour la barre des tâches."""
    palette = {
        "green":  (GREEN,  GREEN_LT),
        "orange": (ORANGE, ORANGE_LT),
        "red":    (RED,    RED_LT),
    }
    bg, hl = palette.get(color, palette["orange"])
    img  = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    m = 4
    draw.ellipse([m, m, size - m, size - m], fill=bg)
    hs = size // 4
    draw.ellipse([size // 4, size // 5, size // 4 + hs, size // 5 + hs], fill=hl + "99")
    try:
        font = ImageFont.truetype("arial.ttf", size // 3)
    except (OSError, IOError):
        font = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), "T", font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((size - tw) // 2, (size - th) // 2 - 2), "T", fill="white", font=font)
    return img


# ─── File de logs ──────────────────────────────────────────────────────────────

def _enqueue_log(msg: str):
    """Ajoute un message horodaté dans la file de logs."""
    from datetime import datetime
    ts = datetime.now().strftime("%H:%M:%S")
    try:
        _log_queue.put_nowait(f"[{ts}]  {msg}")
    except queue.Full:
        pass


# ─── Gestionnaire du serveur uvicorn ───────────────────────────────────────────

class ServerManager:
    """Démarre, arrête et surveille le serveur uvicorn."""

    def __init__(self):
        self.process: subprocess.Popen | None = None
        self.running = False

    def start(self):
        if self.process and self.process.poll() is None:
            return
        _enqueue_log("Démarrage du serveur uvicorn…")
        # Utiliser python.exe (pas pythonw.exe) pour le sous-processus uvicorn
        python_exe = Path(sys.executable)
        if python_exe.name.lower() == "pythonw.exe":
            python_exe = python_exe.parent / "python.exe"
        self.process = subprocess.Popen(
            [str(python_exe), "-m", "uvicorn", "backend.main:app",
             "--host", "0.0.0.0", "--port", str(PORT)],
            cwd=str(PROJECT_DIR),
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        self.running = True
        # Thread de capture des logs uvicorn
        threading.Thread(target=self._read_output, daemon=True).start()

    def _read_output(self):
        """Lit les lignes de sortie d'uvicorn et les envoie dans la file."""
        try:
            for line in iter(self.process.stdout.readline, b""):
                decoded = line.decode("utf-8", errors="replace").rstrip()
                if decoded:
                    _enqueue_log(decoded)
        except Exception:
            pass

    def stop(self):
        self.running = False
        if self.process:
            _enqueue_log("Arrêt du serveur…")
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
            self.process = None
        _enqueue_log("Serveur arrêté.")

    def restart(self, on_ready=None):
        self.stop()
        time.sleep(1)
        self.start()
        if on_ready:
            threading.Thread(target=self._wait_ready, args=(on_ready,), daemon=True).start()

    def is_responding(self) -> bool:
        try:
            r = httpx.get(HEALTH_URL, timeout=3)
            return r.status_code == 200
        except Exception:
            return False

    def _wait_ready(self, callback, timeout: int = 45):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.is_responding():
                callback()
                return
            time.sleep(1)
        _enqueue_log("⚠️ Le serveur n'a pas répondu dans les temps.")


# ─── Démarrage automatique Windows ─────────────────────────────────────────────

_AUTOSTART_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def is_autostart_enabled() -> bool:
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, _AUTOSTART_KEY)
        winreg.QueryValueEx(key, APP_NAME)
        winreg.CloseKey(key)
        return True
    except (OSError, FileNotFoundError):
        return False


def set_autostart(enabled: bool):
    if enabled:
        pythonw = Path(sys.executable).parent / "pythonw.exe"
        if not pythonw.exists():
            pythonw = Path(sys.executable)
        cmd = f'"{pythonw}" "{PROJECT_DIR / "launcher.py"}"'
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, _AUTOSTART_KEY, 0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
        winreg.CloseKey(key)
        _enqueue_log("Démarrage automatique avec Windows : activé.")
    else:
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, _AUTOSTART_KEY, 0, winreg.KEY_SET_VALUE)
            winreg.DeleteValue(key, APP_NAME)
            winreg.CloseKey(key)
            _enqueue_log("Démarrage automatique avec Windows : désactivé.")
        except (OSError, FileNotFoundError):
            pass


# ─── Fenêtre tkinter ───────────────────────────────────────────────────────────

class TradingBotWindow:
    """
    Fenêtre de contrôle principale avec :
    - Indicateur de statut (vert / orange / rouge)
    - Zone de logs temps réel (sortie d'uvicorn)
    - Boutons : Ouvrir navigateur, Redémarrer
    - Paramètres : démarrage automatique
    - Bouton "Réduire dans le tray" et "Quitter"
    """

    def __init__(self, server: ServerManager, on_quit):
        self.server     = server
        self.on_quit    = on_quit          # Callback appelé quand l'utilisateur veut quitter
        self._status    = "starting"
        self._start_ts: float | None = None

        # ── Fenêtre
        self.root = tk.Tk()
        self.root.title(APP_TITLE)
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._minimize_to_tray)

        # Taille et centrage
        W, H = 500, 540
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.root.geometry(f"{W}x{H}+{(sw - W) // 2}+{(sh - H) // 2}")

        self._build_ui()

        # Polling récurrents (tous dans le thread principal via after)
        self._poll_logs()
        self._check_status()
        self._tick_uptime()

    # ── Construction de l'interface ────────────────────────────────────────────

    def _build_ui(self):
        # En-tête
        header = tk.Frame(self.root, bg=BG_CARD)
        header.pack(fill="x")
        tk.Label(
            header, text="🤖  Robot de Trading Pédagogique",
            font=("Segoe UI", 13, "bold"), bg=BG_CARD, fg=TEXT,
            pady=14, padx=18, anchor="w",
        ).pack(side="left")
        tk.Label(
            header, text=f"port {PORT}",
            font=("Segoe UI", 9), bg=BG_CARD, fg=TEXT_SEC,
            padx=12,
        ).pack(side="right")

        # ── Statut
        sf = tk.Frame(self.root, bg=BG)
        sf.pack(fill="x", padx=18, pady=(14, 6))

        self._dot_canvas = tk.Canvas(sf, width=14, height=14, bg=BG, highlightthickness=0)
        self._dot_canvas.pack(side="left")
        self._dot = self._dot_canvas.create_oval(2, 2, 12, 12, fill=ORANGE_LT, outline="")

        self._status_lbl = tk.Label(
            sf, text="Démarrage en cours…",
            font=("Segoe UI", 11), bg=BG, fg=TEXT_SEC, padx=10,
        )
        self._status_lbl.pack(side="left")

        self._uptime_lbl = tk.Label(sf, text="", font=("Segoe UI", 10), bg=BG, fg=TEXT_SEC)
        self._uptime_lbl.pack(side="right")

        # ── Boutons principaux
        bf = tk.Frame(self.root, bg=BG)
        bf.pack(fill="x", padx=18, pady=(0, 10))

        self._make_btn(bf, "🌐  Ouvrir le navigateur", self._open_browser,
                       bg=ACCENT, fg="white", abg="#388bfd").pack(side="left", padx=(0, 8))
        self._make_btn(bf, "🔄  Redémarrer le serveur", self._restart,
                       bg=BG_INPUT, fg=TEXT, abg=BORDER).pack(side="left")

        # ── Séparateur
        tk.Frame(self.root, bg=BORDER, height=1).pack(fill="x", padx=18, pady=(0, 8))

        # ── Zone de logs
        tk.Label(
            self.root, text="📋  Activité récente",
            font=("Segoe UI", 10, "bold"), bg=BG, fg=TEXT_SEC, anchor="w",
        ).pack(fill="x", padx=18)

        log_border = tk.Frame(self.root, bg=BORDER, padx=1, pady=1)
        log_border.pack(fill="both", expand=True, padx=18, pady=(4, 10))

        self._log_text = scrolledtext.ScrolledText(
            log_border, font=("Consolas", 9),
            bg=BG_CARD, fg=TEXT, insertbackground=TEXT,
            relief="flat", wrap="word", state="disabled",
            selectbackground=BG_INPUT,
        )
        self._log_text.pack(fill="both", expand=True)
        # Tags de couleur pour les logs
        self._log_text.tag_config("ok",   foreground=GREEN_LT)
        self._log_text.tag_config("warn", foreground=ORANGE_LT)
        self._log_text.tag_config("err",  foreground=RED_LT)
        self._log_text.tag_config("ts",   foreground=TEXT_SEC)

        # ── Séparateur
        tk.Frame(self.root, bg=BORDER, height=1).pack(fill="x", padx=18, pady=(0, 10))

        # ── Paramètres
        pf = tk.Frame(self.root, bg=BG)
        pf.pack(fill="x", padx=18, pady=(0, 6))
        tk.Label(pf, text="⚙️  Paramètres", font=("Segoe UI", 10, "bold"),
                 bg=BG, fg=TEXT_SEC).pack(anchor="w", pady=(0, 6))

        row = tk.Frame(pf, bg=BG)
        row.pack(fill="x")

        self._autostart_var = tk.BooleanVar(value=is_autostart_enabled())
        cb = tk.Checkbutton(
            row, text="Démarrer automatiquement avec Windows",
            variable=self._autostart_var, command=self._toggle_autostart,
            font=("Segoe UI", 10), bg=BG, fg=TEXT,
            selectcolor=BG_INPUT, activebackground=BG,
            relief="flat", cursor="hand2",
        )
        cb.pack(side="left")

        # ── Mises à jour
        tk.Frame(pf, bg=BORDER, height=1).pack(fill="x", pady=(10, 6))

        upd_row = tk.Frame(pf, bg=BG)
        upd_row.pack(fill="x")

        tk.Label(upd_row, text="Mises à jour :",
                 font=("Segoe UI", 10), bg=BG, fg=TEXT).pack(side="left")

        self._update_lbl = tk.Label(
            upd_row, text="Non vérifiées",
            font=("Segoe UI", 9), bg=BG, fg=TEXT_SEC, padx=8,
        )
        self._update_lbl.pack(side="left")

        self._make_btn(upd_row, "⚙ Configurer", self._configure_repo,
                       bg=BG_INPUT, fg=TEXT_SEC, abg=BORDER).pack(side="right", padx=(4, 0))
        self._make_btn(upd_row, "🔍 Vérifier", self._check_updates,
                       bg=BG_INPUT, fg=TEXT, abg=BORDER).pack(side="right")

        # ── Boutons du bas
        bottom = tk.Frame(self.root, bg=BG)
        bottom.pack(fill="x", padx=18, pady=(4, 16))

        self._make_btn(bottom, "⬇  Réduire dans le tray", self._minimize_to_tray,
                       bg=BG_INPUT, fg=TEXT, abg=BORDER).pack(side="left")
        self._make_btn(bottom, "✕  Arrêter et quitter", self._quit,
                       bg="#3d1a1a", fg=RED_LT, abg="#6b2929").pack(side="right")

    def _make_btn(self, parent, text, cmd, bg, fg, abg):
        return tk.Button(
            parent, text=text, command=cmd,
            font=("Segoe UI", 10), bg=bg, fg=fg,
            relief="flat", padx=12, pady=6, cursor="hand2",
            activebackground=abg, activeforeground=fg,
            bd=0,
        )

    # ── Logs ───────────────────────────────────────────────────────────────────

    def _poll_logs(self):
        """Vide la file de logs et met à jour le widget (toutes les 100 ms)."""
        try:
            while True:
                msg = _log_queue.get_nowait()
                self._append_log(msg)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_logs)

    def _append_log(self, msg: str):
        self._log_text.configure(state="normal")

        # Détecter le tag de couleur
        tag = None
        ml = msg.lower()
        if any(k in ml for k in ("error", "erreur", "exception", "failed", "critical")):
            tag = "err"
        elif any(k in ml for k in ("warning", "warn", "attention")):
            tag = "warn"
        elif any(k in ml for k in ("started", "démarr", "actif", "ready", "application startup")):
            tag = "ok"

        if tag:
            self._log_text.insert("end", msg + "\n", tag)
        else:
            self._log_text.insert("end", msg + "\n")

        # Limiter à 300 lignes
        lines = int(self._log_text.index("end-1c").split(".")[0])
        if lines > 300:
            self._log_text.delete("1.0", "80.0")

        self._log_text.configure(state="disabled")
        self._log_text.see("end")

    # ── Statut & uptime ────────────────────────────────────────────────────────

    def _check_status(self):
        """Lance une vérification HTTP dans un thread toutes les 6 secondes."""
        def _do_check():
            ok = self.server.is_responding()
            if ok:
                if self._start_ts is None:
                    self._start_ts = time.time()
                self.root.after(0, lambda: self._set_status("running"))
            elif self._status == "running":
                self.root.after(0, lambda: self._set_status("error"))
            elif self._status == "starting":
                if self.server.process and self.server.process.poll() is not None:
                    self.root.after(0, lambda: self._set_status("error"))

        threading.Thread(target=_do_check, daemon=True).start()
        self.root.after(6000, self._check_status)

    def _set_status(self, status: str):
        self._status = status
        cfg = {
            "starting": (ORANGE_LT, "Démarrage en cours…",  TEXT_SEC),
            "running":  (GREEN_LT,  "Serveur actif",         GREEN_LT),
            "error":    (RED_LT,    "Serveur hors ligne",    RED_LT),
        }
        dot_color, label, fg = cfg.get(status, cfg["starting"])
        self._dot_canvas.itemconfig(self._dot, fill=dot_color)
        self._status_lbl.config(text=label, fg=fg)
        if status != "running":
            self._start_ts = None
            self._uptime_lbl.config(text="")

    def _tick_uptime(self):
        """Met à jour le compteur de temps de fonctionnement chaque seconde."""
        if self._start_ts and self._status == "running":
            e = int(time.time() - self._start_ts)
            self._uptime_lbl.config(text=f"⏱ {e // 3600:02d}:{(e % 3600) // 60:02d}:{e % 60:02d}")
        self.root.after(1000, self._tick_uptime)

    # ── Actions ────────────────────────────────────────────────────────────────

    def _open_browser(self):
        webbrowser.open(BASE_URL)

    def _restart(self):
        self._set_status("starting")
        self._start_ts = None
        threading.Thread(
            target=lambda: self.server.restart(
                on_ready=lambda: self.root.after(0, lambda: self._set_status("running"))
            ),
            daemon=True,
        ).start()

    def _toggle_autostart(self):
        set_autostart(self._autostart_var.get())

    # ── Mises à jour ───────────────────────────────────────────────────────────

    def _check_updates(self):
        """Lance la vérification de mises à jour dans un thread de fond."""
        self._update_lbl.config(text="Vérification…", fg=TEXT_SEC)

        def _do_check():
            try:
                from updater import check_for_updates
                result = check_for_updates()
            except Exception as e:
                self.root.after(0, lambda: self._update_lbl.config(
                    text=f"Erreur : {e}", fg=RED_LT))
                return

            if result.get("error"):
                err = result["error"]
                self.root.after(0, lambda: self._update_lbl.config(
                    text=err.split("\n")[0], fg=ORANGE_LT))
                return

            if result.get("available"):
                rv = result["remote_version"]
                lv = result["local_version"]

                def _prompt():
                    self._update_lbl.config(
                        text=f"Mise à jour disponible ! ({rv})", fg=GREEN_LT)
                    if messagebox.askyesno(
                        "Mise à jour disponible",
                        f"Une nouvelle version est disponible !\n\n"
                        f"  Version actuelle : {lv}\n"
                        f"  Nouvelle version : {rv}\n\n"
                        f"Appliquer la mise à jour maintenant ?\n"
                        f"(Le serveur sera redémarré automatiquement.)",
                    ):
                        self._apply_update()

                self.root.after(0, _prompt)
            else:
                lv = result["local_version"]
                self.root.after(0, lambda: self._update_lbl.config(
                    text=f"À jour ({lv})", fg=GREEN_LT))

        threading.Thread(target=_do_check, daemon=True).start()

    def _apply_update(self):
        """Arrête le serveur, applique la mise à jour, redémarre."""
        self._update_lbl.config(text="Mise à jour en cours…", fg=ORANGE_LT)
        _enqueue_log("=== Application de la mise à jour ===")
        self.server.stop()

        def _do_apply():
            try:
                from updater import apply_update

                def progress(msg: str):
                    _enqueue_log(msg)

                ok = apply_update(progress=progress)
            except Exception as e:
                _enqueue_log(f"❌ Erreur mise à jour : {e}")
                ok = False

            def _after():
                if ok:
                    self._update_lbl.config(text="Mise à jour appliquée !", fg=GREEN_LT)
                    _enqueue_log("Redémarrage du serveur…")
                    self._set_status("starting")
                    self.server.restart(
                        on_ready=lambda: self.root.after(
                            0, lambda: self._set_status("running")
                        )
                    )
                    messagebox.showinfo(
                        "Mise à jour terminée",
                        "La mise à jour a été appliquée avec succès.\n"
                        "Le serveur a été redémarré.",
                    )
                else:
                    self._update_lbl.config(text="Échec de la mise à jour", fg=RED_LT)
                    messagebox.showerror(
                        "Erreur",
                        "La mise à jour a échoué.\n"
                        "Consultez les logs pour plus de détails.",
                    )
                    self.server.start()

            self.root.after(0, _after)

        threading.Thread(target=_do_apply, daemon=True).start()

    def _configure_repo(self):
        """Ouvre une boîte de dialogue pour configurer le dépôt GitHub."""
        try:
            from updater import get_config, set_repo, set_auto_check
        except Exception:
            messagebox.showerror("Erreur", "Module updater.py introuvable.")
            return

        cfg = get_config()
        current_repo = cfg.get("github_repo") or ""

        dlg = tk.Toplevel(self.root)
        dlg.title("Configurer les mises à jour")
        dlg.configure(bg=BG)
        dlg.resizable(False, False)
        dlg.grab_set()

        W, H = 420, 200
        pw = self.root.winfo_x() + (500 - W) // 2
        ph = self.root.winfo_y() + (540 - H) // 2
        dlg.geometry(f"{W}x{H}+{pw}+{ph}")

        tk.Label(dlg, text="Dépôt GitHub :", font=("Segoe UI", 10, "bold"),
                 bg=BG, fg=TEXT).pack(anchor="w", padx=18, pady=(16, 2))
        tk.Label(dlg, text="Format : utilisateur/nom-du-depot  (ex: jean/robot-trading)",
                 font=("Segoe UI", 9), bg=BG, fg=TEXT_SEC).pack(anchor="w", padx=18)

        repo_var = tk.StringVar(value=current_repo)
        entry = tk.Entry(dlg, textvariable=repo_var, font=("Consolas", 10),
                         bg=BG_INPUT, fg=TEXT, insertbackground=TEXT,
                         relief="flat", bd=6)
        entry.pack(fill="x", padx=18, pady=(6, 4))
        entry.focus_set()

        auto_var = tk.BooleanVar(value=cfg.get("auto_check", True))
        tk.Checkbutton(dlg, text="Vérifier automatiquement au démarrage",
                       variable=auto_var, font=("Segoe UI", 10),
                       bg=BG, fg=TEXT, selectcolor=BG_INPUT,
                       activebackground=BG, relief="flat").pack(
            anchor="w", padx=18, pady=(0, 12))

        def _save():
            repo = repo_var.get().strip().strip("/")
            if repo:
                set_repo(repo)
                _enqueue_log(f"Dépôt GitHub configuré : {repo}")
            set_auto_check(auto_var.get())
            dlg.destroy()
            self._update_lbl.config(text="Non vérifiées", fg=TEXT_SEC)

        btn_row = tk.Frame(dlg, bg=BG)
        btn_row.pack(fill="x", padx=18)
        self._make_btn(btn_row, "Enregistrer", _save,
                       bg=ACCENT, fg="white", abg="#388bfd").pack(side="right")
        self._make_btn(btn_row, "Annuler", dlg.destroy,
                       bg=BG_INPUT, fg=TEXT, abg=BORDER).pack(side="right", padx=(0, 8))

    def _minimize_to_tray(self):
        self.root.withdraw()

    def _quit(self):
        if messagebox.askyesno(
            "Quitter",
            "Arrêter le serveur et quitter l'application ?\n\n"
            "Les sessions paper trading seront suspendues.",
            icon="warning",
        ):
            self.on_quit()

    def show(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def run(self):
        self.root.mainloop()


# ─── Application principale ────────────────────────────────────────────────────

class TradingBotApp:
    """Orchestre la fenêtre tkinter (thread principal) et l'icône tray (thread)."""

    def __init__(self):
        self.server = ServerManager()
        self.window = TradingBotWindow(self.server, on_quit=self._do_quit)
        self._tray: pystray.Icon | None = None

    # ── Tray ───────────────────────────────────────────────────────────────────

    def _build_tray_menu(self):
        return pystray.Menu(
            pystray.MenuItem("🤖 Robot de Trading", None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("🌐 Ouvrir le navigateur",
                             lambda i, m: webbrowser.open(BASE_URL)),
            pystray.MenuItem("📋 Afficher la fenêtre",
                             lambda i, m: self.window.root.after(0, self.window.show)),
            pystray.MenuItem("🔄 Redémarrer le serveur",
                             lambda i, m: self.window.root.after(0, self.window._restart)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "🚀 Démarrer avec Windows",
                lambda i, m: set_autostart(not is_autostart_enabled()),
                checked=lambda item: is_autostart_enabled(),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("❌ Arrêter et quitter",
                             lambda i, m: self.window.root.after(0, self._do_quit)),
        )

    def _set_tray_icon(self, color: str, title: str):
        if self._tray:
            self._tray.icon  = _make_icon(color)
            self._tray.title = title

    # ── Cycle de vie ───────────────────────────────────────────────────────────

    def _do_quit(self):
        """Arrêt propre : serveur → tray → fenêtre."""
        self.server.stop()
        if self._tray:
            try:
                self._tray.stop()
            except Exception:
                pass
        self.window.root.destroy()
        sys.exit(0)

    def _monitor_loop(self):
        """Redémarre automatiquement le serveur s'il crashe."""
        while self.server.running:
            time.sleep(15)
            if self.server.running and not self.server.is_responding():
                _enqueue_log("⚠️ Serveur ne répond plus — redémarrage automatique…")
                self._set_tray_icon("orange", "Robot de Trading — Redémarrage…")
                self.window.root.after(0, lambda: self.window._set_status("starting"))

                def on_back():
                    self._set_tray_icon("green", "Robot de Trading — ✅ Actif")
                    self.window.root.after(0, lambda: self.window._set_status("running"))

                self.server.restart(on_ready=on_back)

    def run(self):
        # 1. Démarrer le serveur
        self.server.start()

        # 2. Créer l'icône tray et la lancer dans un thread daemon
        self._tray = pystray.Icon(
            APP_NAME,
            _make_icon("orange"),
            "Robot de Trading — Démarrage…",
            self._build_tray_menu(),
        )
        threading.Thread(target=self._tray.run, daemon=True).start()

        # 3. Quand le serveur est prêt : ouvrir le navigateur + mettre à jour les icônes
        def on_ready():
            self._set_tray_icon("green", "Robot de Trading — ✅ Actif")
            self.window.root.after(0, lambda: self.window._set_status("running"))
            webbrowser.open(BASE_URL)

        threading.Thread(
            target=self.server._wait_ready,
            args=(on_ready,),
            daemon=True,
        ).start()

        # 4. Surveillance auto-redémarrage
        threading.Thread(target=self._monitor_loop, daemon=True).start()

        # 5. Vérification auto des mises à jour au démarrage (après 8s)
        def _startup_update_check():
            time.sleep(8)
            try:
                from updater import check_for_updates, get_config
                cfg = get_config()
                if not cfg.get("auto_check", True):
                    return
                if not (cfg.get("github_repo") or "").strip():
                    return
                result = check_for_updates()
                if result.get("available"):
                    rv = result["remote_version"]
                    lv = result["local_version"]
                    _enqueue_log(f"🔔 Mise à jour disponible : {rv} (actuelle : {lv})")
                    self.window.root.after(0, lambda: (
                        self.window._update_lbl.config(
                            text=f"Mise à jour disponible ! ({rv})", fg=GREEN_LT),
                    ))
            except Exception:
                pass

        threading.Thread(target=_startup_update_check, daemon=True).start()

        # 6. Boucle tkinter (bloquant — thread principal)
        self.window.run()


# ─── Point d'entrée ────────────────────────────────────────────────────────────

def _log_error(msg: str):
    try:
        from datetime import datetime
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}\n")
    except Exception:
        pass


def _show_fatal(msg: str):
    _log_error(msg)
    try:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "Robot de Trading — Erreur critique",
            f"{msg}\n\nConsultez launcher_errors.log pour plus de détails.",
        )
        root.destroy()
    except Exception:
        pass


if __name__ == "__main__":
    try:
        app = TradingBotApp()
        app.run()
    except Exception:
        import traceback
        _show_fatal(traceback.format_exc())
