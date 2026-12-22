@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem Ban dung tren may tinh: KHONG can dang nhap, chi nghe 127.0.0.1 (nguoi khac khong vao duoc).
set ADMPRO_AUTH=off
echo.
echo   Dang mo ADM-Pro tai http://127.0.0.1:8765/  (dong cua so nay de tat)
echo.
python -W ignore -m admpro --host 127.0.0.1
pause
