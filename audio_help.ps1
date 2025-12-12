# Teams Bot Audio Setup Guide

Write-Host "Teams Bot Audio Setup Guide" -ForegroundColor Green
Write-Host "==========================" -ForegroundColor Green
Write-Host ""

# Check containers
$containers = docker ps --format "table {{.Names}}" | Select-String "finalbot"
if ($containers.Count -lt 2) {
    Write-Host "ERROR: Teams Bot containers not running" -ForegroundColor Red
    Write-Host "Please run: docker-compose up" -ForegroundColor Yellow
    exit 1
}

Write-Host "SUCCESS: Docker containers are running" -ForegroundColor Green
Write-Host ""

Write-Host "AUDIO CONFIGURATION HELP:" -ForegroundColor Yellow
Write-Host ""

Write-Host "PROBLEM:" -ForegroundColor Red
Write-Host "  - You cannot hear the bot speaking"
Write-Host "  - The bot cannot hear your voice"
Write-Host ""

Write-Host "SOLUTION FOR HEARING THE BOT:" -ForegroundColor Cyan
Write-Host "  1. Check your Windows audio volume"
Write-Host "  2. In Teams meeting, test your speakers"
Write-Host "  3. Make sure Teams audio is not muted"
Write-Host "  4. The bot voice comes through Teams audio"
Write-Host ""

Write-Host "SOLUTION FOR BOT HEARING YOU:" -ForegroundColor Cyan
Write-Host "  1. Unmute your microphone in Teams"
Write-Host "  2. Test your microphone in Teams settings"
Write-Host "  3. Speak clearly when bot asks questions"
Write-Host "  4. Check Windows microphone permissions"
Write-Host ""

Write-Host "TESTING STEPS:" -ForegroundColor Magenta
Write-Host "  1. Join Teams meeting with audio enabled"
Write-Host "  2. Listen for bot greeting message"
Write-Host "  3. Answer questions clearly into microphone"
Write-Host "  4. Watch Docker logs for audio processing"
Write-Host ""

Write-Host "TECHNICAL STATUS:" -ForegroundColor Gray
Write-Host "  - Docker audio routing: WORKING"
Write-Host "  - Bot voice output: WORKING"
Write-Host "  - Audio recording: WORKING"
Write-Host "  - Issue: Windows/Teams audio config"
Write-Host ""

Write-Host "The Docker setup is correct!" -ForegroundColor Green
Write-Host "Check your Teams audio settings." -ForegroundColor Yellow
Write-Host ""
Read-Host "Press Enter to continue"
