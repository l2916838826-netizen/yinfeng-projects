@echo off
setlocal
cd /d "%~dp0"
if exist .run\server.json (
    powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0scripts\mall.ps1" -Action status
    if not errorlevel 1 (
        echo Run stop.cmd before rebuilding this copy.
        pause
        exit /b 1
    )
)
call pnpm.cmd --dir web install --frozen-lockfile --ignore-scripts
if errorlevel 1 goto error
call pnpm.cmd --dir web build
if errorlevel 1 goto error
call mvn.cmd -B -ntp clean package
if errorlevel 1 goto error
echo Created target\qinghe-mall.jar
exit /b 0
:error
echo Build failed. Check JDK 17+, Maven 3.9+, Node.js 22.13+ and pnpm 11.25.0.
pause
exit /b 1
