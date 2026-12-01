@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First installation is required. Starting INSTALL_AND_RUN.bat...
  call INSTALL_AND_RUN.bat
  exit /b %errorlevel%
)
echo Starting local server...
echo Do not close this window while using the site.
".venv\Scripts\python.exe" launch_local.py
if errorlevel 1 goto failed
pause

exit /b 0
:failed
echo Server did not start. See error above.
pause
exit /b 1
