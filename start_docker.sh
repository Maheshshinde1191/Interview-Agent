#!/bin/bash
# Docker startup script for Teams Bot Web Integration

echo "🐳 Starting Teams Bot with Docker..."
echo "======================================"

# Check if Docker is running
if ! docker info >/dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker first."
    exit 1
fi

echo "✅ Docker is running"

# Check if docker-compose is available
if ! command -v docker-compose >/dev/null 2>&1; then
    echo "❌ docker-compose not found. Please install docker-compose."
    exit 1
fi

echo "✅ docker-compose is available"

# Clean up any existing containers
echo "🧹 Cleaning up existing containers..."
docker-compose down --remove-orphans >/dev/null 2>&1 || true

# Build and start the services
echo "🏗️ Building and starting services..."
docker-compose up --build

echo "👋 Docker deployment completed!"
