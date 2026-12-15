@echo off
setlocal
chcp 65001 >nul
title MIHWAR - Start
cd /d "%~dp0"

echo ============================================
echo   MIHWAR ^| محور - سجل السيناريوهات الافتراضية
echo ============================================

where docker >nul 2>&1
if errorlevel 1 (
  echo [X] Docker Desktop is not installed. Install it first - see docs\INSTALLATION_GUIDE.md
  echo [X] برنامج Docker Desktop غير مثبت. راجع دليل التثبيت.
  pause
  exit /b 1
)

docker info >nul 2>&1
if not errorlevel 1 goto dockerok
echo [..] Starting Docker Desktop / جار تشغيل Docker Desktop ...
if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
set /a tries=0
:waitdocker
timeout /t 5 /nobreak >nul
docker info >nul 2>&1
if not errorlevel 1 goto dockerok
set /a tries+=1
if %tries% LSS 36 goto waitdocker
echo [X] Docker did not start within 3 minutes. Start Docker Desktop manually and retry.
echo [X] لم يبدأ Docker خلال 3 دقائق. شغله يدويا ثم أعد المحاولة.
pause
exit /b 1
:dockerok

powershell -NoProfile -ExecutionPolicy Bypass -File "deployment\windows\init-env.ps1"
if errorlevel 1 (
  echo [X] Could not create .env
  pause
  exit /b 1
)

echo [..] Starting MIHWAR services / جار تشغيل خدمات النظام ...
docker compose up -d --build
if errorlevel 1 (
  echo [X] docker compose failed. See the messages above.
  pause
  exit /b 1
)

echo [..] Waiting for the system / بانتظار جاهزية النظام ...
powershell -NoProfile -ExecutionPolicy Bypass -File "deployment\windows\wait-ready.ps1" -Port 8080
if errorlevel 1 (
  echo [X] The system did not become ready. Run: docker compose logs backend
  pause
  exit /b 1
)

echo [OK] MIHWAR is running at http://localhost:8080
echo [OK] النظام يعمل على العنوان http://localhost:8080
start "" "http://localhost:8080"
timeout /t 5 >nul
exit /b 0
