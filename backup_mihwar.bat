@echo off
setlocal
chcp 65001 >nul
title MIHWAR - Backup
cd /d "%~dp0"
echo [..] MIHWAR backup / نسخ احتياطي لبيانات النظام
docker compose ps --status running db | find "db" >nul
if errorlevel 1 (
  echo [X] The system is not running. Start it with start_mihwar.bat first.
  echo [X] النظام غير مشغل. شغله أولا.
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "deployment\windows\backup.ps1"
if errorlevel 1 (
  echo [X] Backup failed.
  pause
  exit /b 1
)
echo [OK] Saved in the backups folder / حفظت النسخة في مجلد backups
if not "%1"=="/quiet" pause
