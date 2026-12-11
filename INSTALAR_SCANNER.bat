@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0infra\scanner\Instalar.ps1"
set "RESULTADO=%ERRORLEVEL%"
pause
exit /b %RESULTADO%
