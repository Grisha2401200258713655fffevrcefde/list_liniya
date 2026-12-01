@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title List i Liniya 7.3 - login auth
where py >nul 2>nul
if %errorlevel%==0 (
    set "PY=py -3"
) else (
    where python >nul 2>nul
    if errorlevel 1 (
        echo ERROR: Python 3.11+ not found.
        echo Install it from https://www.python.org/downloads/windows/
        pause
        exit /b 1
    )
    set "PY=python"
)
%PY% -c "import sys; assert sys.version_info >= (3,11), 'Python 3.11 or newer is required'"
if errorlevel 1 goto failed
echo [1/4] Preparing Python environment...
if not exist ".venv\Scripts\python.exe" (
    %PY% -m venv .venv
    if errorlevel 1 goto failed
)
echo [2/4] Installing API dependencies...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo [3/4] Creating SQLite database...
".venv\Scripts\python.exe" -c "import server; server.init_db(); print('SQLite OK')"
if errorlevel 1 goto failed
echo [4/4] First administrator...
".venv\Scripts\python.exe" server.py has-admin >nul
if errorlevel 1 (
    echo Create an administrator: NAME, LOGIN, email for contact, then password.
    echo The PASSWORD and LOGIN will NOT be saved in this bat file.
    ".venv\Scripts\python.exe" server.py create-admin
    if errorlevel 1 goto failed
) else (
    echo Existing administrator account found. Your password and data are preserved.
)
echo.
echo SHOP:       http://127.0.0.1:8000/
echo LOGIN:      http://127.0.0.1:8000/#/login
echo ADMIN:      http://127.0.0.1:8000/#/admin
echo EDITOR:     http://127.0.0.1:8000/#/editor
echo API DOCS:   http://127.0.0.1:8000/api/docs
echo Keep this window OPEN while using the shop.
".venv\Scripts\python.exe" launch_local.py
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo.
echo Installation stopped. Check error above.
pause
exit /b 1
