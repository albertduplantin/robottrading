@echo off
REM ═══════════════════════════════════════════════════════
REM  debug.bat — Lance le robot AVEC la console visible
REM  Utilise si start.bat ne semble rien faire.
REM  Ferme cette fenêtre pour arrêter le serveur.
REM ═══════════════════════════════════════════════════════
cd /d "%~dp0"
echo Demarrage du Robot de Trading (mode debug)...
echo.
python launcher.py
echo.
echo Le serveur s'est arrete.
pause
