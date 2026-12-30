@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PY=python"
where python >nul 2>&1
if errorlevel 1 set "PY=py -3"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
%PY% -c "import flask, numpy, onnxruntime" >nul 2>&1
if not errorlevel 1 goto run
echo Missing local packages. Creating .venv with requirements.txt ...
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
if not exist ".venv\Scripts\python.exe" goto failed
set "PY=.venv\Scripts\python.exe"
%PY% -m pip install -r requirements.txt
if errorlevel 1 goto failed
:run
%PY% run.py --open %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo Please check Python 3.11-3.13, internet access and the port. See README.md.
pause
exit /b 1
