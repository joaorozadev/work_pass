@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

where pwsh >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    pwsh -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
)

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [WorkPass] Nao foi possivel concluir a inicializacao. Veja a mensagem acima.
    pause
    exit /b %ERRORLEVEL%
)
endlocal
