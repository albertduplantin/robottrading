@echo off
REM ═══════════════════════════════════════════════════════════════════════
REM  autostart_install.bat — Installe le démarrage automatique avec Windows
REM
REM  Utilise le Registre Windows (HKCU\...\Run) — même méthode que
REM  le menu "Démarrer avec Windows" du tray icon.
REM  Apparaît dans le Gestionnaire des Tâches > Applications de démarrage.
REM
REM  ⚡ MÉTHODE RECOMMANDÉE : lancer start.bat, puis clic-droit sur
REM     l'icône dans la barre des tâches → "🚀 Démarrer avec Windows"
REM
REM  Pour désinstaller : double-cliquer sur autostart_remove.bat
REM ═══════════════════════════════════════════════════════════════════════

cd /d "%~dp0"
set PROJECT_DIR=%~dp0
REM Enlever le backslash final
if "%PROJECT_DIR:~-1%"=="\" set PROJECT_DIR=%PROJECT_DIR:~0,-1%

REM Trouver pythonw.exe à côté de python.exe
for /f "tokens=*" %%i in ('where python 2^>nul') do (
    set PYTHON_EXE=%%i
    goto :found
)
:found
if "%PYTHON_EXE%"=="" (
    echo ERREUR : Python introuvable dans le PATH.
    echo Assure-toi que Python est installé et dans le PATH.
    pause
    exit /b 1
)

REM pythonw.exe est dans le même dossier que python.exe
for %%i in ("%PYTHON_EXE%") do set PYTHON_DIR=%%~dpi
set PYTHONW=%PYTHON_DIR%pythonw.exe

REM Si pythonw n'existe pas, utiliser python (avec fenêtre visible)
if not exist "%PYTHONW%" set PYTHONW=%PYTHON_EXE%

set REG_KEY=HKCU\Software\Microsoft\Windows\CurrentVersion\Run
set REG_NAME=RobotTrading
set REG_VALUE="%PYTHONW%" "%PROJECT_DIR%\launcher.py"

REM Écrire dans le registre (pas besoin d'admin pour HKCU)
REG ADD "%REG_KEY%" /v "%REG_NAME%" /t REG_SZ /d %REG_VALUE% /f >nul

if %ERRORLEVEL% neq 0 (
    echo ERREUR lors de l'écriture dans le registre.
    pause
    exit /b 1
)

echo.
echo  Démarrage automatique installé !
echo.
echo  Le Robot de Trading démarrera automatiquement à chaque connexion Windows.
echo  Il apparaît dans : Gestionnaire des tâches ^> Applications de démarrage
echo.
echo  Note : tu peux aussi activer/désactiver depuis le menu tray
echo         ^(clic droit sur l'icone dans la barre des taches^)
echo.
pause
