@echo off
setlocal
chcp 65001 >nul
title MIHWAR - Backup (no Docker)
cd /d "%~dp0"
rem Use /quiet when scheduling it in Task Scheduler: it then never waits for a key press.
set QUIET=
if /i "%~1"=="/quiet" set QUIET=1
powershell -NoProfile -ExecutionPolicy Bypass -File "deployment\windows-native\backup.ps1"
if errorlevel 1 (
  echo [X] Backup failed. / فشل النسخ الاحتياطي.
  if not defined QUIET pause
  exit /b 1
)
echo [OK] / اكتمل النسخ الاحتياطي.
if not defined QUIET pause
exit /b 0
