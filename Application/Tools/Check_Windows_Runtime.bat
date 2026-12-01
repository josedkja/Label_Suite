@echo off
setlocal DisableDelayedExpansion
"%~dp0..\Runtime\python.exe" -I -B "%~dp0runtime_smoke.py"
if errorlevel 1 (
  echo Windows runtime check failed. Do not disable antivirus or retry printing.
  pause
  exit /b 1
)
pause
