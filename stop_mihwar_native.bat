@echo off
setlocal
chcp 65001 >nul
title MIHWAR - Stop (no Docker)
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "deployment\windows-native\stop.ps1"
if errorlevel 1 (
  pause
  exit /b 1
)
echo [OK] / تم إيقاف النظام مع الاحتفاظ بالبيانات.
timeout /t 5 >nul
exit /b 0
