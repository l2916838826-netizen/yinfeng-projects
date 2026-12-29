@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0scripts\mall.ps1" -Action stop
if errorlevel 1 (
    echo Check .run\server.log.
    pause
    exit /b 1
)
endlocal
