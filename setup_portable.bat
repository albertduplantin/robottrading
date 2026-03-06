@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title Configuration Portable — Robot de Trading

set "DIR=%~dp0"
set "DIR=%DIR:~0,-1%"
set "PYDIR=%DIR%\python"
set "PY=%PYDIR%\python.exe"
set "PYW=%PYDIR%\pythonw.exe"
set "PY_VERSION=3.11.9"
set "PY_URL=https://www.python.org/ftp/python/%PY_VERSION%/python-%PY_VERSION%-embed-amd64.zip"
set "PY_ZIP=%TEMP%\py_embed_%PY_VERSION%.zip"

echo.
echo  ╔══════════════════════════════════════════════════════╗
echo  ║      Robot de Trading Pédagogique                    ║
echo  ║      Installation Portable                           ║
echo  ║                                                      ║
echo  ║  Python sera installé DANS le dossier du projet.    ║
echo  ║  Aucune installation système requise.                ║
echo  ╚══════════════════════════════════════════════════════╝
echo.
echo  Répertoire d'installation : %DIR%
echo.

:: ── Vérifier si déjà installé ───────────────────────────────────────────────
if exist "%PY%" (
    echo  Python portable déjà présent. Mise à jour des paquets uniquement...
    echo.
    goto :install_deps
)

:: ── 1. Télécharger Python embarqué ─────────────────────────────────────────
echo  [1/4] Téléchargement de Python %PY_VERSION% portable (~15 Mo)...
echo        Veuillez patienter...
echo.

powershell -NoProfile -Command ^
  "try { Invoke-WebRequest -Uri '%PY_URL%' -OutFile '%PY_ZIP%' -UseBasicParsing; Write-Host 'OK' } catch { Write-Host 'ERREUR:' $_.Exception.Message }"

if not exist "%PY_ZIP%" (
    echo.
    echo  ❌ Echec du téléchargement. Vérifiez votre connexion et réessayez.
    pause & exit /b 1
)
echo  ✅ Python téléchargé.
echo.

:: ── 2. Extraire Python ──────────────────────────────────────────────────────
echo  [2/4] Extraction de Python dans le dossier "python\"...

if not exist "%PYDIR%" mkdir "%PYDIR%"

powershell -NoProfile -Command ^
  "Expand-Archive -Path '%PY_ZIP%' -DestinationPath '%PYDIR%' -Force"

if not exist "%PY%" (
    echo  ❌ Extraction échouée.
    pause & exit /b 1
)

:: Activer site-packages : décommenter "import site" dans le fichier ._pth
powershell -NoProfile -Command ^
  "$f = Get-ChildItem '%PYDIR%' -Filter '*._pth' | Select-Object -First 1; " ^
  "if ($f) { (Get-Content $f.FullName) -replace '#import site', 'import site' | Set-Content $f.FullName; Write-Host 'site-packages activé.' }"

echo  ✅ Python extrait.
echo.

:: ── 3. Installer pip ────────────────────────────────────────────────────────
echo  [3/4] Installation de pip...

powershell -NoProfile -Command ^
  "Invoke-WebRequest -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile '%TEMP%\get-pip.py' -UseBasicParsing"

if not exist "%TEMP%\get-pip.py" (
    echo  ❌ Impossible de télécharger pip.
    pause & exit /b 1
)

"%PY%" "%TEMP%\get-pip.py" -q --no-warn-script-location
if %errorlevel% neq 0 (
    echo  ❌ Echec de l'installation de pip.
    pause & exit /b 1
)
echo  ✅ Pip installé.
echo.

:install_deps
:: ── 4. Installer les dépendances ────────────────────────────────────────────
echo  [4/4] Installation des dépendances Python...
echo        (fastapi, uvicorn, ccxt, pandas, numpy, pystray, pillow...)
echo        Durée estimée : 3 à 8 minutes selon la connexion.
echo.

"%PY%" -m pip install -q --no-warn-script-location -r "%DIR%\requirements.txt"

if %errorlevel% neq 0 (
    echo.
    echo  ❌ Erreur lors de l'installation des dépendances.
    echo     Relancez ce script pour réessayer.
    pause & exit /b 1
)
echo.
echo  ✅ Toutes les dépendances sont installées.
echo.

:: ── Raccourci sur le bureau ─────────────────────────────────────────────────
echo  Création du raccourci sur le bureau...

powershell -NoProfile -Command ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$desktop = [Environment]::GetFolderPath('Desktop'); " ^
  "$link = $ws.CreateShortcut(\"$desktop\Robot Trading.lnk\"); " ^
  "$link.TargetPath = '%PYW%'; " ^
  "$link.Arguments = '\"%DIR%\launcher.py\"'; " ^
  "$link.WorkingDirectory = '%DIR%'; " ^
  "$link.Description = 'Robot de Trading Pedagogique'; " ^
  "$link.Save(); Write-Host 'Raccourci créé.'"

echo.

:: ── Résumé ──────────────────────────────────────────────────────────────────
echo  ╔══════════════════════════════════════════════════════╗
echo  ║  ✅ Installation terminée !                          ║
echo  ║                                                      ║
echo  ║  Un raccourci "Robot Trading" a été créé             ║
echo  ║  sur votre bureau. Double-cliquez dessus             ║
echo  ║  pour lancer l'application.                          ║
echo  ║                                                      ║
echo  ║  Python est dans le dossier "python\" du projet.     ║
echo  ║  Rien n'a été installé sur votre système.            ║
echo  ╚══════════════════════════════════════════════════════╝
echo.

set /p "LAUNCH=  Lancer le Robot de Trading maintenant ? (O/N) : "
if /i "!LAUNCH!" == "O" (
    start "" "%PYW%" "%DIR%\launcher.py"
    echo  Démarrage en cours...
)
echo.
pause
