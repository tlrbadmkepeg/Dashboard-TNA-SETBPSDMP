@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo SETUP PERTAMA KALI DASHBOARD TNA
py -m venv .venv
if errorlevel 1 (
  echo Python 3 tidak ditemukan. Instal Python 3.11+.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Instalasi belum berhasil.
  pause
  exit /b 1
)
set TNA_COOKIE_SECURE=0
python manage.py setup-admins
pause
