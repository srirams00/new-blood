@echo off
setlocal
cd /d "%~dp0"

echo ============================================
echo LifeFlow - Starting Application
echo ============================================

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    pause
    exit /b 1
)

python -c "import flask" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Flask is not installed. Please run setup.bat first.
    pause
    exit /b 1
)

echo [INFO] Local URL: http://127.0.0.1:5000
echo [INFO] Press Ctrl+C to stop the server.
echo.

python app.py
if errorlevel 1 (
    echo.
    echo [ERROR] Application exited with an error. Check the terminal output above.
    pause
    exit /b 1
)

endlocal
