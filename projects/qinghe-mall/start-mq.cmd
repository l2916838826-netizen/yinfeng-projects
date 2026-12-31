@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0scripts\mq.ps1" -Action start %*
if errorlevel 1 (
    echo Cannot start MQ demo. See docs and .run\mq for details.
    if "%~1"=="" pause
    exit /b 1
)
endlocal
