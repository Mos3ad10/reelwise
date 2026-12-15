@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0launch.ps1" -Action Stop %*
if errorlevel 1 (
 pause
 exit /b 1
)
taskkill /FI "WINDOWTITLE eq Reelwise Public Tunnel" /T /F >nul 2>&1
echo Public tunnel stopped.
exit /b 0
