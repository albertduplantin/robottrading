"""
Système de mise à jour automatique via GitHub.

Fonctionnement :
  1. Le développeur modifie le code et lance push_update.bat
     → Met à jour version.txt et pousse sur GitHub

  2. La fenêtre launcher vérifie la version distante au démarrage
     → Si différente, propose une mise à jour en 1 clic

  3. L'utilisateur clique "Appliquer" :
     → Télécharge le ZIP de la branche main depuis GitHub
     → Remplace les fichiers (en préservant la base de données et Python embarqué)
     → Redémarre le serveur

Configuration : update_config.json
  github_repo : "utilisateur/nom-du-depot"
  auto_check  : true / false
"""

import json
import shutil
import zipfile
from pathlib import Path

import httpx

PROJECT_DIR = Path(__file__).parent
CONFIG_FILE = PROJECT_DIR / "update_config.json"
VERSION_FILE = PROJECT_DIR / "version.txt"

# Fichiers et dossiers à ne JAMAIS écraser lors d'une mise à jour
EXCLUDE = {
    "python",               # Python embarqué (~300 Mo, inchangé)
    "trading.db",           # Base de données paper trading
    "update_config.json",   # Configuration locale
    ".env",                 # Clés API Binance
    "launcher_errors.log",
    "_update.zip",          # Fichier temporaire
    "_update_tmp",          # Dossier temporaire
}


# ─── Config ────────────────────────────────────────────────────────────────────

def get_config() -> dict:
    if CONFIG_FILE.exists():
        try:
            return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"github_repo": None, "auto_check": True}


def _save_config(cfg: dict):
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def set_repo(repo: str):
    """Enregistre l'adresse du dépôt GitHub (ex: 'jean/robot-trading')."""
    cfg = get_config()
    cfg["github_repo"] = repo.strip().strip("/")
    _save_config(cfg)


def set_auto_check(enabled: bool):
    cfg = get_config()
    cfg["auto_check"] = enabled
    _save_config(cfg)


# ─── Version ───────────────────────────────────────────────────────────────────

def get_local_version() -> str:
    """Lit la version locale depuis version.txt."""
    if VERSION_FILE.exists():
        return VERSION_FILE.read_text(encoding="utf-8").strip()
    return "(initiale)"


def _get_remote_version(repo: str) -> str | None:
    """Lit version.txt depuis GitHub (branche main)."""
    url = f"https://raw.githubusercontent.com/{repo}/main/version.txt"
    try:
        r = httpx.get(url, timeout=8, follow_redirects=True)
        if r.status_code == 200:
            return r.text.strip()
    except Exception:
        pass
    return None


# ─── Vérification ──────────────────────────────────────────────────────────────

def check_for_updates() -> dict:
    """
    Vérifie si une mise à jour est disponible.

    Retourne un dict :
      available       : bool
      local_version   : str
      remote_version  : str   (si disponible)
      error           : str   (si erreur)
    """
    cfg = get_config()
    repo = (cfg.get("github_repo") or "").strip()

    if not repo:
        return {
            "available": False,
            "error": "Aucun dépôt GitHub configuré.\nCliquez sur ⚙ Configurer.",
        }

    local = get_local_version()
    remote = _get_remote_version(repo)

    if remote is None:
        return {
            "available": False,
            "error": "Impossible de joindre GitHub.\nVérifiez votre connexion internet.",
        }

    return {
        "available": remote != local,
        "local_version":  local,
        "remote_version": remote,
        "error": None,
    }


# ─── Application de la mise à jour ─────────────────────────────────────────────

def apply_update(progress=None) -> bool:
    """
    Télécharge et applique la dernière version depuis GitHub.

    progress : callable(str) appelé avec des messages de progression.
    Retourne True si la mise à jour a été appliquée avec succès.
    """
    def log(msg: str):
        if progress:
            progress(msg)

    cfg = get_config()
    repo = (cfg.get("github_repo") or "").strip()
    if not repo:
        log("Erreur : aucun dépôt GitHub configuré.")
        return False

    tmp_zip = PROJECT_DIR / "_update.zip"
    tmp_dir = PROJECT_DIR / "_update_tmp"

    try:
        # ── 1. Télécharger le ZIP de la branche main ──────────────────────────
        zip_url = f"https://github.com/{repo}/archive/refs/heads/main.zip"
        log("Connexion à GitHub…")

        with httpx.stream("GET", zip_url, timeout=120, follow_redirects=True) as r:
            r.raise_for_status()
            total = int(r.headers.get("content-length", 0))
            downloaded = 0
            with open(tmp_zip, "wb") as f:
                for chunk in r.iter_bytes(chunk_size=65536):
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total > 0:
                        pct = int(downloaded / total * 100)
                        log(f"Téléchargement… {pct}%  ({downloaded // 1024} Ko / {total // 1024} Ko)")
                    else:
                        log(f"Téléchargement… {downloaded // 1024} Ko reçus")

        # ── 2. Extraire ────────────────────────────────────────────────────────
        log("Extraction des fichiers…")
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)

        with zipfile.ZipFile(tmp_zip) as zf:
            zf.extractall(tmp_dir)

        # Le contenu est dans un sous-dossier "reponame-main/"
        sources = [d for d in tmp_dir.iterdir() if d.is_dir()]
        if not sources:
            log("Erreur : archive vide ou corrompue.")
            return False
        source = sources[0]

        # ── 3. Appliquer les fichiers ─────────────────────────────────────────
        log("Application des fichiers…")
        count = 0
        for item in source.iterdir():
            if item.name in EXCLUDE:
                continue
            dest = PROJECT_DIR / item.name
            if item.is_dir():
                if dest.exists():
                    shutil.rmtree(dest)
                shutil.copytree(item, dest)
            else:
                shutil.copy2(item, dest)
            count += 1

        # ── 4. Mettre à jour la version locale ────────────────────────────────
        remote_ver = _get_remote_version(repo)
        if remote_ver:
            VERSION_FILE.write_text(remote_ver, encoding="utf-8")

        log(f"✅ Mise à jour terminée ({count} éléments mis à jour).")
        return True

    except Exception as e:
        log(f"❌ Erreur : {e}")
        return False

    finally:
        for path in (tmp_zip, tmp_dir):
            try:
                if path.is_file():
                    path.unlink()
                elif path.is_dir():
                    shutil.rmtree(path)
            except Exception:
                pass
