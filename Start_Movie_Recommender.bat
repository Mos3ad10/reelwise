@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0launch.ps1" -Action Start %*
if errorlevel 1 (
 echo Startup failed. Read the message above and logs\launcher.log.
 pause
 exit /b 1
)
echo Starting public test tunnel...
start "Reelwise Public Tunnel" powershell.exe -NoExit -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0Start_Public_Tunnel.ps1"
echo The tunnel window will display your public HTTPS link.
exit /b 0
