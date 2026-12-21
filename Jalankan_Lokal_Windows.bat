@echo off
chcp 65001 >nul
cd /d "%~dp0"
set TNA_COOKIE_SECURE=0
set TNA_PUBLIC_BASE_URL=http://127.0.0.1:8000
if not exist ".venv\Scripts\python.exe" (
  echo Jalankan Pertama_Kali_Windows.bat terlebih dahulu.
  pause
  exit /b 1
)
start "" "http://127.0.0.1:8000"
.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
pause
