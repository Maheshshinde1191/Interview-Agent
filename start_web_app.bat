@echo off
REM Start web application for development on Windows

echo 🚀 Starting web application for Teams bot...

REM Navigate to web directory
cd web

REM Install dependencies if needed
if not exist "node_modules" (
    echo 📦 Installing dependencies...
    npm install
)

REM Start development server
echo 🌐 Starting Vite development server on port 5174...
npm run dev

echo ✅ Web application is ready at http://localhost:5174
