@echo off
cd /d "%~dp0"
where python >nul 2>&1
if errorlevel 1 (
    py -3 server.py --stop
) else (
    python server.py --stop
)
if errorlevel 1 pause
