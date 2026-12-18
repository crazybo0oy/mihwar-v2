@echo off
setlocal
chcp 65001 >nul
title MIHWAR - Start (no Docker)
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "deployment\windows-native\start.ps1"
if errorlevel 1 (
  echo [X] MIHWAR did not start. / لم يبدأ النظام. راجع مجلد logs
  pause
  exit /b 1
)
timeout /t 5 >nul
exit /b 0
