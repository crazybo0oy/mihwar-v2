@echo off
setlocal
chcp 65001 >nul
title MIHWAR - Install (no Docker)
cd /d "%~dp0"
echo [..] Installing MIHWAR without Docker / تثبيت محور دون Docker ...
powershell -NoProfile -ExecutionPolicy Bypass -File "deployment\windows-native\install.ps1"
if errorlevel 1 (
  echo [X] Installation failed. See the message above. / فشل التثبيت، راجع الرسالة أعلاه.
  pause
  exit /b 1
)
echo [OK] / اكتمل التثبيت. شغل النظام بالملف start_mihwar_native.bat
pause
exit /b 0
