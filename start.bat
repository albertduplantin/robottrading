@echo off
REM ═══════════════════════════════════════════════════════
REM  Robot de Trading Pédagogique — Lanceur Windows
REM  Double-cliquer sur ce fichier pour tout démarrer.
REM  Lance l'application en arrière-plan (icône dans le tray).
REM  Pour voir les logs : utiliser debug.bat à la place.
REM ═══════════════════════════════════════════════════════
cd /d "%~dp0"

REM ─── Si le serveur tourne déjà, juste ouvrir le navigateur ───
powershell -NoProfile -Command ^
  "try { (New-Object Net.WebClient).DownloadString('http://localhost:8000/api/strategies') | Out-Null; exit 0 } catch { exit 1 }" ^
  >nul 2>&1
if %errorlevel%==0 (
    echo Serveur deja actif — ouverture du navigateur...
    start "" "http://localhost:8000"
    goto :end
)

REM ─── Trouver pythonw.exe (sans fenetre console) ───────────────
set PYTHONW=

REM 1) Chercher via where (fonctionne avec toutes les installations)
for /f "tokens=*" %%i in ('where pythonw 2^>nul') do (
    set PYTHONW=%%i
    goto :launch
)

REM 2) Dériver depuis python.exe (même dossier, remplacer .exe)
for /f "tokens=*" %%i in ('where python 2^>nul') do (
    for %%j in ("%%i") do set _PYDIR=%%~dpj
    if exist "%_PYDIR%pythonw.exe" (
        set PYTHONW=%_PYDIR%pythonw.exe
        goto :launch
    )
)

REM 3) Chemins connus en fallback
if exist "%USERPROFILE%\miniconda3\pythonw.exe"    set "PYTHONW=%USERPROFILE%\miniconda3\pythonw.exe"
if exist "%USERPROFILE%\anaconda3\pythonw.exe"     set "PYTHONW=%USERPROFILE%\anaconda3\pythonw.exe"
if exist "%LOCALAPPDATA%\miniconda3\pythonw.exe"   set "PYTHONW=%LOCALAPPDATA%\miniconda3\pythonw.exe"
for %%v in (313 312 311 310 39) do (
    if exist "%LOCALAPPDATA%\Programs\Python\Python%%v\pythonw.exe" (
        set "PYTHONW=%LOCALAPPDATA%\Programs\Python\Python%%v\pythonw.exe"
    )
)

:launch
if not "%PYTHONW%"=="" (
    REM Lancer sans fenetre (mode silencieux)
    start "" "%PYTHONW%" "%~dp0launcher.py"
    goto :end
)

REM 4) Fallback final : python normal (fenetre visible brievement)
echo Note: pythonw introuvable, lancement avec python standard...
start "" python "%~dp0launcher.py"

:end
