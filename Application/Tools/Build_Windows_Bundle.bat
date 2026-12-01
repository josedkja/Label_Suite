@echo off
setlocal DisableDelayedExpansion
py -3.14 -I -B "%~dp0build_bundle.py"
if errorlevel 1 (
  echo Build did not complete. Use official Windows x64 Python 3.14.10 with Tcl/Tk.
  pause
  exit /b 1
)
pause
