@echo off
setlocal
chcp 65001 >nul
title MIHWAR - Restore (no Docker)
cd /d "%~dp0"
if "%~1"=="" (
  echo Usage: restore_mihwar_native.bat "C:\MIHWAR2-Backups\mihwar-YYYYMMDD-HHMMSS"
  echo الاستخدام: اسحب مجلد النسخة الاحتياطية وأفلته على هذا الملف.
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "deployment\windows-native\restore.ps1" -BackupDir "%~1"
if errorlevel 1 (
  echo [X] Restore failed. Read the message above. / فشلت الاستعادة، راجع الرسالة أعلاه.
  pause
  exit /b 1
)
echo [OK] / اكتملت الاستعادة.
pause
exit /b 0
