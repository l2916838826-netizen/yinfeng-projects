@echo off
chcp 65001 >nul
cd /d %~dp0
echo 正在启动健身房会员管理系统...
start "" http://127.0.0.1:8000
python server.py
pause
