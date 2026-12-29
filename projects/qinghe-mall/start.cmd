@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0scripts\mall.ps1" -Action start %*
if errorlevel 1 (
    echo Cannot start the application.
    pause
    exit /b 1
)
endlocal
