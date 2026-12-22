@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem Ban CO dang nhap bang ma (de thu tinh nang dang nhap/quan tri). Ma admin nam trong admin_code.txt (khong dua len git).
if not exist admin_code.txt python -c "import secrets;print(\"ADMIN-\"+secrets.token_hex(4).upper())" > admin_code.txt
set /p ADMPRO_ADMIN_CODE=<admin_code.txt
echo.
echo   MA DANG NHAP ADMIN: %ADMPRO_ADMIN_CODE%   (luu trong admin_code.txt)
echo   Dang mo ADM-Pro tai http://127.0.0.1:8765/  (dong cua so nay de tat)
echo.
python -W ignore -m admpro
pause
