@echo off
setlocal DisableDelayedExpansion
set "LS_PACKAGE_ROOT=%~dp0"
if "%LS_PACKAGE_ROOT:~0,2%"=="\\" (
  echo Extract the complete package to a local drive. UNC launch paths are blocked.
  pause
  exit /b 1
)
if not exist "%~dp0Application\Runtime\pythonw.exe" (
  echo The bundled runtime is missing. Extract ALL folders from the full ZIP.
  echo Nothing has been installed. Do not run the installer from inside the ZIP.
  pause
  exit /b 1
)
if not exist "%~dp0Application\install.pyw" (
  echo Application files are missing. Extract the complete ZIP and retry.
  pause
  exit /b 1
)
start "" /b "%~dp0Application\Runtime\pythonw.exe" -I -B "%~dp0Application\install.pyw"
if errorlevel 1 (
  echo The graphical installer could not start. Extract the complete ZIP and retry.
  pause
  exit /b 1
)
endlocal
