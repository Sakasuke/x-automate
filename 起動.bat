@echo off
chcp 65001 > nul
cd /d "%~dp0"
echo X自動化システム 起動中...
python app_gui.py
pause
