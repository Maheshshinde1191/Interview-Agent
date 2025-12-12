#!/bin/bash

# Start web application for development
echo "🚀 Starting web application for Teams bot..."

# Navigate to web directory
cd web

# Install dependencies if needed
if [ ! -d "node_modules" ]; then
    echo "📦 Installing dependencies..."
    npm install
fi

# Start development server
echo "🌐 Starting Vite development server on port 5174..."
npm run dev

echo "✅ Web application is ready at http://localhost:5174"
