@echo off
chcp 65001 >nul
REM Test lokal di Windows — start Vercel dev server, trigger test, bunyi speaker.
REM
REM Prasyarat:
REM   - Node.js 20+   (https://nodejs.org)
REM   - Vercel CLI     : npm i -g vercel
REM   - Python 3.11+  dengan: py -m pip install websocket-client gTTS
REM
REM Cara pakai:
REM   cd qris-speaker-midtrans
REM   run-local-test.bat

setlocal enabledelayedexpansion

cd /d "%~dp0"

REM === Deteksi python command (py launcher atau python) ===
set "PYCMD="
where py >nul 2>&1 && set "PYCMD=py"
if "%PYCMD%"=="" where python >nul 2>&1 && set "PYCMD=python"

if "%PYCMD%"=="" (
  echo [ERROR] Python belum terinstall atau belum di PATH.
  echo         Install dari https://www.python.org/ (centang "Add to PATH")
  exit /b 1
)
echo Using Python: %PYCMD%

echo === Cek dependency ===
where node >nul 2>&1 || (echo [ERROR] Node.js belum install. Install dari https://nodejs.org & exit /b 1)
where vercel >nul 2>&1 || (echo [ERROR] Vercel CLI belum install. Jalankan: npm i -g vercel & exit /b 1)
%PYCMD% -c "import websocket" 2>nul || (
  echo [ERROR] websocket-client belum install.
  echo         Jalankan: %PYCMD% -m pip install websocket-client gTTS
  exit /b 1
)

if not exist "vercel\.env.local" (
  echo [ERROR] vercel\.env.local belum ada. Copy dari .env.local.example dan isi dulu.
  echo         copy vercel\.env.local.example vercel\.env.local
  exit /b 1
)

REM Load env vars dari .env.local
for /f "tokens=1,* delims==" %%a in (vercel\.env.local) do (
  set "%%a=%%b"
)

if "%NTFY_TOPIC%"=="" (
  echo [ERROR] NTFY_TOPIC belum di-set di vercel\.env.local
  exit /b 1
)

echo.
echo === Topic: %NTFY_TOPIC% ===
echo.

echo Start Vercel dev server di port 3000...
start "vercel-dev" cmd /k "vercel dev --listen 3000 --cwd vercel"

echo   Tunggu 15 detik untuk first-time setup...
timeout /t 15 /nobreak >nul

echo.
echo === Cek health endpoint ===
curl -s http://localhost:3000/api/health

echo.
echo === Start listener Python di window baru ===
start "qris-listener" cmd /k "set NTFY_TOPIC=%NTFY_TOPIC% && %PYCMD% phone\listener.py"

echo.
echo Tunggu 3 detik listener siap...
timeout /t 3 /nobreak >nul

echo.
echo === Trigger test endpoint ===
set NOMINAL=25000
echo Bunyikan test nominal Rp %NOMINAL%...
curl -s "http://localhost:3000/api/test?nominal=%NOMINAL%"

echo.
echo.
echo ============================================================
echo  Speaker laptop harus bunyi dalam 3-5 detik:
echo    "Test pembayaran masuk sebesar Rp 25.000"
echo.
echo  Kalau bunyi -^> setup berhasil! Lanjut deploy ke Vercel cloud.
echo  Kalau tidak -^> cek window "qris-listener" untuk error log.
echo ============================================================
echo.
echo Tekan tombol apa saja untuk matikan listener ^& Vercel...
pause >nul

echo.
echo === Cleanup ===
taskkill /fi "WINDOWTITLE eq qris-listener*" /f >nul 2>&1
taskkill /fi "WINDOWTITLE eq vercel-dev*" /f >nul 2>&1
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :3000 ^| findstr LISTENING') do (
  taskkill /pid %%a /f >nul 2>&1
)
echo Selesai.
endlocal