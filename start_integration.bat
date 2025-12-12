@echo off
REM Teams Bot Web Integration Startup Script
REM Batch version for Windows (most compatible)

echo Teams Bot Web Integration Startup
echo ==================================================

REM Check if Python is available
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python not found. Please install Python first.
    pause
    exit /b 1
)
echo [OK] Python found and available

REM Check if Node.js is available
node --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Node.js not found. Please install Node.js first.
    pause
    exit /b 1
)
echo [OK] Node.js found and available

REM Check if web directory exists
if not exist "web" (
    echo ERROR: Web directory not found!
    pause
    exit /b 1
)
echo [OK] Web directory found

REM Check if web dependencies are installed
if not exist "web\node_modules" (
    echo Installing web dependencies...
    cd web
    call npm install
    if %errorlevel% neq 0 (
        echo ERROR: Failed to install web dependencies
        cd ..
        pause
        exit /b 1
    )
    cd ..
    echo [OK] Web dependencies installed successfully
) else (
    echo [OK] Web dependencies already installed
)

REM Start web application in background
echo Starting web application...
start /B powershell -Command "cd web; npm run dev"

REM Wait a moment for web app to start
echo Waiting for web application to start...
timeout /t 5 /nobreak >nul

REM Start the Teams bot
echo Starting Teams bot...
python teams_bot.py

echo.
echo Bot process completed. Press any key to exit.
pause >nul
