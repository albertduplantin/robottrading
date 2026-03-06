@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title Envoyer une mise à jour — Robot de Trading

cd /d "%~dp0"

echo.
echo  ╔══════════════════════════════════════════════════╗
echo  ║     Envoi d'une mise à jour sur GitHub           ║
echo  ╚══════════════════════════════════════════════════╝
echo.

:: ── Vérifier git ────────────────────────────────────────────────────────────
where git >nul 2>&1
if %errorlevel% neq 0 (
    echo  ❌ Git non trouvé.
    echo     Installez Git depuis https://git-scm.com/downloads
    echo     puis relancez ce script.
    pause & exit /b 1
)

:: ── Vérifier que c'est un dépôt git ─────────────────────────────────────────
git rev-parse --is-inside-work-tree >nul 2>&1
if %errorlevel% neq 0 (
    echo  ❌ Ce dossier n'est pas encore un dépôt Git.
    echo.
    echo     Pour initialiser :
    echo       1. Créez un dépôt sur https://github.com/new
    echo       2. Lancez ces commandes dans ce dossier :
    echo             git init
    echo             git remote add origin https://github.com/VOUS/NOM-DU-DEPOT.git
    echo             git branch -M main
    echo.
    pause & exit /b 1
)

:: ── Mettre à jour version.txt avec la date/heure actuelle ───────────────────
for /f "tokens=1-3 delims=/ " %%a in ('date /t') do set DATEP=%%c-%%b-%%a
for /f "tokens=1-2 delims=: " %%a in ('time /t') do set TIMEP=%%a:%%b
set VERSION=%DATEP% %TIMEP%
echo %VERSION%> version.txt
echo  Version : %VERSION%
echo.

:: ── Afficher les fichiers modifiés ───────────────────────────────────────────
echo  Fichiers modifiés :
git status --short
echo.

:: ── Message de commit ────────────────────────────────────────────────────────
set /p "MSG=  Description des modifications : "
if "!MSG!" == "" set MSG=Mise à jour du %VERSION%

:: ── Commit et push ──────────────────────────────────────────────────────────
git add -A
git commit -m "!MSG!"

if %errorlevel% neq 0 (
    echo.
    echo  ℹ️ Aucune modification à envoyer (déjà à jour).
    pause & exit /b 0
)

echo.
echo  Envoi vers GitHub...
git push

if %errorlevel% == 0 (
    echo.
    echo  ✅ Mise à jour envoyée avec succès !
    echo.
    echo     Votre fils recevra une notification au prochain démarrage
    echo     du Robot de Trading, ou en cliquant sur "Vérifier les mises à jour".
) else (
    echo.
    echo  ❌ Erreur lors de l'envoi.
    echo     Vérifiez votre connexion et que le dépôt GitHub est bien configuré.
)

echo.
pause
