@echo off
REM Docker startup script for Teams Bot Web Integration (Windows)

echo 🐳 Starting Teams Bot with Docker...
echo ======================================

REM Check if Docker is running
docker info >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Docker is not running. Please start Docker Desktop first.
    pause
    exit /b 1
)

echo ✅ Docker is running

REM Check if docker-compose is available
docker-compose --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ docker-compose not found. Please install docker-compose.
    pause
    exit /b 1
)

echo ✅ docker-compose is available

REM Clean up any existing containers
echo 🧹 Cleaning up existing containers...
docker-compose down --remove-orphans >nul 2>&1

REM Build and start the services
echo 🏗️ Building and starting services...
docker-compose up --build

echo 👋 Docker deployment completed!
pause
