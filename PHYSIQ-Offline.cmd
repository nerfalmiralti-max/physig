@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Missing Python environment. Follow docs\OFFLINE_DEMO.md before the event.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m experiments.offline_demo %*
if errorlevel 1 (
  echo Check docs\OFFLINE_DEMO.md for troubleshooting.
  pause
  exit /b 1
)
endlocal
