@echo off
setlocal
cd /d "%~dp0"

echo ============================================
echo LifeFlow - Windows Setup
echo ============================================

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.10+ and re-run setup.bat.
    exit /b 1
)

python --version

python -m pip --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] pip is not available for this Python installation.
    echo Run: python -m ensurepip --upgrade
    exit /b 1
)

if exist "packages" (
    echo [INFO] Offline packages directory found. Installing without internet...
    python -m pip install --user --no-index --find-links=packages -r requirements.txt
) else (
    echo [INFO] Installing dependencies from requirements.txt...
    python -m pip install --user -r requirements.txt
)

if errorlevel 1 (
    echo [ERROR] Dependency installation failed.
    echo Check college computer permissions or verify compatible wheels inside packages\.
    exit /b 1
)

echo.
echo [SUCCESS] Setup complete.
echo Next steps:
echo   1. Optional: python -m scripts.seed_admin
echo   2. Run: start.bat  (or python app.py)
echo ============================================
endlocal
