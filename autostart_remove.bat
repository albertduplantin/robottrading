@echo off
REM ═══════════════════════════════════════════════════════════════════════
REM  autostart_remove.bat — Désinstalle le démarrage automatique
REM ═══════════════════════════════════════════════════════════════════════

set REG_KEY=HKCU\Software\Microsoft\Windows\CurrentVersion\Run
set REG_NAME=RobotTrading

REG DELETE "%REG_KEY%" /v "%REG_NAME%" /f >nul 2>&1

if %ERRORLEVEL% equ 0 (
    echo.
    echo  Démarrage automatique désinstallé.
    echo  Le serveur ne démarrera plus automatiquement.
    echo.
) else (
    echo.
    echo  Entrée "%REG_NAME%" non trouvée ^(déjà supprimée ?^).
    echo.
)
pause
