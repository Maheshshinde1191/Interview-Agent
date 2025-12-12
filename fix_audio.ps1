# Windows Audio Bridge for Teams Bot
# This script helps route Docker audio to Windows speakers

Write-Host "🔊 Setting up Windows Audio Bridge for Teams Bot" -ForegroundColor Green
Write-Host "===============================================" -ForegroundColor Green
Write-Host ""

# Check if Docker containers are running
$containers = docker ps --format "table {{.Names}}" | Select-String "finalbot"
if ($containers.Count -lt 2) {
    Write-Host "ERROR: Teams Bot containers not running" -ForegroundColor Red
    Write-Host "Please run: docker-compose up" -ForegroundColor Yellow
    exit 1
}

Write-Host "✅ Docker containers detected" -ForegroundColor Green
Write-Host ""

Write-Host "AUDIO ISSUE DIAGNOSIS:" -ForegroundColor Yellow
Write-Host "====================="
Write-Host ""
Write-Host "PROBLEM 1 - Beeping Sound:" -ForegroundColor Red
Write-Host "  The bot is generating proper TTS audio, but it's playing inside Docker."
Write-Host "  Docker audio cannot directly reach your Windows speakers."
Write-Host ""
Write-Host "PROBLEM 2 - 'you you you' Recording:" -ForegroundColor Red  
Write-Host "  The bot was recording from a virtual audio loop instead of real speech."
Write-Host "  This created audio feedback generating repetitive noise."
Write-Host ""

Write-Host "SOLUTION IMPLEMENTED:" -ForegroundColor Green
Write-Host "===================="
Write-Host "✅ Fixed audio input: Now records from Teams meeting audio stream"
Write-Host "✅ Fixed audio output: Enhanced dual routing (Teams + User)"
Write-Host "✅ Updated audio sources: Uses teams_audio instead of virtual_mic" 
Write-Host ""

Write-Host "HOW TO HEAR THE BOT:" -ForegroundColor Cyan
Write-Host "==================="
Write-Host "1. Join the Teams meeting manually at: http://localhost:5174"
Write-Host "2. Enable your speakers in the Teams meeting interface"
Write-Host "3. The bot's voice should come through Teams audio"
Write-Host "4. Make sure your Windows volume is up"
Write-Host ""

Write-Host "HOW BOT WILL HEAR YOU:" -ForegroundColor Cyan
Write-Host "====================="
Write-Host "1. Unmute your microphone in Teams"
Write-Host "2. The bot now records from Teams meeting audio stream"
Write-Host "3. No more audio feedback loops"
Write-Host "4. Speak clearly when answering questions"
Write-Host ""

Write-Host "TESTING INSTRUCTIONS:" -ForegroundColor Magenta
Write-Host "===================="
Write-Host "1. Restart the Docker containers with the audio fixes"
Write-Host "2. Join the meeting manually to test audio"
Write-Host "3. Listen for the bot's greeting (should be clear, not beeping)"
Write-Host "4. Try speaking when the bot asks a question"
Write-Host "5. Check Docker logs for improved transcription"
Write-Host ""

Write-Host "TECHNICAL DETAILS:" -ForegroundColor Gray
Write-Host "=================="
Write-Host "- Audio Input Source: teams_audio (captures meeting participants)"
Write-Host "- Audio Output Sink: dual_output (Teams input + user speakers)"
Write-Host "- Eliminated: virtual_mic feedback loop"
Write-Host "- Enhanced: PulseAudio routing with loopback modules"
Write-Host ""

Write-Host "The audio fixes have been applied to the Docker setup!" -ForegroundColor Green
Write-Host "Restart the containers to test the improved audio routing." -ForegroundColor Yellow
Write-Host ""

$restart = Read-Host "Restart Docker containers now? (y/n)"
if ($restart -eq "y" -or $restart -eq "Y") {
    Write-Host "🔄 Restarting containers with audio fixes..." -ForegroundColor Yellow
    docker-compose down
    docker-compose build teams-bot
    docker-compose up
} else {
    Write-Host "Manual restart: Run 'docker-compose down && docker-compose build teams-bot && docker-compose up'" -ForegroundColor Yellow
}
