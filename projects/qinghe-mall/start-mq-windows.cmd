@echo off
setlocal
cd /d "%~dp0"
call "%~dp0start-mq.cmd" -Native %*
if errorlevel 1 (
    echo See the Windows setup section in the MQ guide.
    if "%~1"=="" pause
    exit /b 1
)
endlocal
