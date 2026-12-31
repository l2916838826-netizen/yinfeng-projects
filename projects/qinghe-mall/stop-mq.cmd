@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0scripts\mq.ps1" -Action stop
if errorlevel 1 (
    echo Cannot stop MQ demo. See .run\mq for details.
    exit /b 1
)
endlocal
