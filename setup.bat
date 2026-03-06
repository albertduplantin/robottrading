@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title Installation — Robot de Trading Pédagogique

echo.
echo  ╔══════════════════════════════════════════════════╗
echo  ║       Robot de Trading Pédagogique               ║
echo  ║       Installation automatique                   ║
echo  ╚══════════════════════════════════════════════════╝
echo.

set "SCRIPT_DIR=%~dp0"
set "SCRIPT_DIR=%SCRIPT_DIR:~0,-1%"
set "PYTHON="
set "PYTHONW="

:: ── 1. Chercher Python ──────────────────────────────────────────────────────
echo  [1/4] Recherche de Python...

:: Chercher dans PATH d'abord
for /f "tokens=*" %%i in ('where python 2^>nul') do (
    if not defined PYTHON set "PYTHON=%%i"
)

:: Chercher dans les emplacements courants de Miniconda / Anaconda
if not defined PYTHON (
    for %%P in (
        "%USERPROFILE%\miniconda3\python.exe"
        "%USERPROFILE%\Miniconda3\python.exe"
        "%USERPROFILE%\anaconda3\python.exe"
        "%LOCALAPPDATA%\miniconda3\python.exe"
        "C:\ProgramData\miniconda3\python.exe"
        "C:\miniconda3\python.exe"
    ) do (
        if not defined PYTHON if exist %%P set "PYTHON=%%P"
    )
)

if defined PYTHON (
    for /f "tokens=2" %%v in ('"%PYTHON%" --version 2^>^&1') do set "PYVER=%%v"
    echo       Trouvé : Python !PYVER! dans %PYTHON%
    goto :python_ok
)

:: Python introuvable → télécharger Miniconda via PowerShell
echo       Python non trouvé. Téléchargement de Miniconda en cours...
echo       (peut prendre 1-3 minutes selon votre connexion)
echo.

set "CONDA_INSTALLER=%TEMP%\miniconda_setup.exe"
set "CONDA_DIR=%USERPROFILE%\miniconda3"

powershell -NoProfile -Command ^
  "Invoke-WebRequest -Uri 'https://repo.anaconda.com/miniconda/Miniconda3-latest-Windows-x86_64.exe' -OutFile '%CONDA_INSTALLER%' -UseBasicParsing"

if not exist "%CONDA_INSTALLER%" (
    echo.
    echo  ❌ Echec du téléchargement. Installez Python 3.10+ manuellement :
    echo     https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
)

echo       Installation silencieuse de Miniconda...
"%CONDA_INSTALLER%" /InstallationType=JustMe /RegisterPython=1 /S /D="%CONDA_DIR%"

if not exist "%CONDA_DIR%\python.exe" (
    echo.
    echo  ❌ Echec de l'installation de Miniconda.
    echo     Installez Python 3.10+ depuis https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
)
set "PYTHON=%CONDA_DIR%\python.exe"
echo       Miniconda installé dans %CONDA_DIR%

:python_ok
echo       Python OK !
echo.

:: Trouver pythonw (pour lancer sans console)
set "PYTHONW=%PYTHON:python.exe=pythonw.exe%"
if not exist "%PYTHONW%" set "PYTHONW=%PYTHON%"

:: ── 2. Installer les dépendances ────────────────────────────────────────────
echo  [2/4] Installation des dépendances Python...
echo       (fastapi, uvicorn, ccxt, pandas, numpy, pystray...)
echo.

"%PYTHON%" -m pip install -q --upgrade pip
"%PYTHON%" -m pip install -q -r "%SCRIPT_DIR%\requirements.txt"

if %errorlevel% neq 0 (
    echo.
    echo  ❌ Erreur lors de l'installation des dépendances.
    echo     Vérifiez votre connexion internet et relancez setup.bat.
    echo.
    pause
    exit /b 1
)
echo       Dépendances installées avec succès !
echo.

:: ── 3. Raccourci sur le bureau ──────────────────────────────────────────────
echo  [3/4] Création du raccourci sur le bureau...

powershell -NoProfile -Command ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$desktop = [System.Environment]::GetFolderPath('Desktop'); " ^
  "$s = $ws.CreateShortcut(\"$desktop\Robot Trading.lnk\"); " ^
  "$s.TargetPath = '%PYTHONW%'; " ^
  "$s.Arguments = '\"%SCRIPT_DIR%\launcher.py\"'; " ^
  "$s.WorkingDirectory = '%SCRIPT_DIR%'; " ^
  "$s.Description = 'Robot de Trading Pédagogique'; " ^
  "$s.Save()"

if %errorlevel% == 0 (
    echo       Raccourci "Robot Trading" créé sur le bureau !
) else (
    echo       (Raccourci non créé, vous pouvez lancer start.bat manuellement)
)
echo.

:: ── 4. Démarrage automatique ────────────────────────────────────────────────
echo  [4/4] Démarrage automatique avec Windows ?
echo.
set /p "AUTOSTART=      Démarrer automatiquement au démarrage de Windows ? (O/N) : "
if /i "!AUTOSTART!" == "O" (
    "%PYTHON%" -c ^
      "import winreg, sys; ^
       key=winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Run', 0, winreg.KEY_SET_VALUE); ^
       winreg.SetValueEx(key, 'RobotTrading', 0, winreg.REG_SZ, r'\"!PYTHONW!\" \"!SCRIPT_DIR!\launcher.py\"'); ^
       winreg.CloseKey(key); ^
       print('Démarrage automatique activé !')"
    echo       Activé ! Visible dans Gestionnaire des tâches → Démarrage.
) else (
    echo       Ignoré. Vous pourrez l'activer depuis la fenêtre du lanceur.
)
echo.

:: ── Terminé ──────────────────────────────────────────────────────────────────
echo  ╔══════════════════════════════════════════════════╗
echo  ║     ✅ Installation terminée !                   ║
echo  ║                                                  ║
echo  ║  → Double-cliquez sur "Robot Trading"            ║
echo  ║    sur votre bureau pour démarrer.               ║
echo  ║                                                  ║
echo  ║  → Ou relancez setup.bat à tout moment pour      ║
echo  ║    mettre à jour les dépendances.                ║
echo  ╚══════════════════════════════════════════════════╝
echo.

set /p "LAUNCH=  Lancer le Robot de Trading maintenant ? (O/N) : "
if /i "!LAUNCH!" == "O" (
    start "" "%PYTHONW%" "%SCRIPT_DIR%\launcher.py"
)

pause
