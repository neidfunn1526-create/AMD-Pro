@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Dang mo ADM-Pro tai http://127.0.0.1:8765/  (dong cua so nay de tat)
python -W ignore -m admpro
pause
