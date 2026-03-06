@echo off
REM ═══════════════════════════════════════════════════════
REM  stop.bat — Arrête toutes les instances du robot
REM  Utilise si le robot ne répond plus ou si tu veux
REM  repartir de zéro avant de relancer start.bat.
REM ═══════════════════════════════════════════════════════
echo Arret de toutes les instances du Robot de Trading...
echo.

REM Tuer les processus launcher (pythonw)
taskkill /F /IM pythonw.exe >nul 2>&1 && echo [OK] Launcher arrete || echo [-] Aucun launcher en cours

REM Libérer le port 8000
for /f "tokens=5" %%a in ('netstat -aon 2^>nul ^| findstr ":8000 "') do (
    if not "%%a"=="0" (
        taskkill /F /PID %%a >nul 2>&1
    )
)
echo [OK] Port 8000 libere

echo.
echo Tout est arrete. Tu peux relancer start.bat.
pause
