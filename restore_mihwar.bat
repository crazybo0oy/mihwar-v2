@echo off
setlocal
chcp 65001 >nul
title MIHWAR - Restore
cd /d "%~dp0"
echo [..] MIHWAR restore / استعادة بيانات النظام من نسخة احتياطية
powershell -NoProfile -ExecutionPolicy Bypass -File "deployment\windows\restore.ps1"
if errorlevel 1 (
  echo [X] Restore did not complete.
  pause
  exit /b 1
)
echo [OK] http://localhost:8080
pause
