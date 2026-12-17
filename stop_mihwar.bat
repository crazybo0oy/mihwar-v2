@echo off
setlocal
chcp 65001 >nul
title MIHWAR - Stop
cd /d "%~dp0"
echo [..] Stopping MIHWAR (data is kept) / جار إيقاف النظام مع الاحتفاظ بالبيانات ...
docker compose stop
if errorlevel 1 (
  echo [X] Could not stop the services. Is Docker Desktop running?
  pause
  exit /b 1
)
echo [OK] MIHWAR stopped. Your data is preserved in the Docker volume "mihwar2_mihwar_pgdata".
echo [OK] تم إيقاف النظام. البيانات محفوظة.
timeout /t 5 >nul
exit /b 0
