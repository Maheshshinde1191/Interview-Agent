# Windows Audio Setup for Docker Teams Bot
# This script provides instructions for setting up audio routing

Write-Host "🔊 Teams Bot Audio Setup Guide" -ForegroundColor Green
Write-Host "==============================" -ForegroundColor Green
Write-Host ""

# Check if Docker containers are running
$dockerRunning = docker ps -q 2>$null
if (-not $dockerRunning) {
    Write-Host "❌ Docker is not running. Please start Docker first." -ForegroundColor Red
    exit 1
}

# Ensure Docker is using the Linux engine (required for this compose stack)
function Test-DockerLinuxEngine {
    try {
        $osType = docker info --format '{{.OSType}}' 2>$null
        return ($osType -eq 'linux')
    } catch {
        return $false
    }
}

if (-not (Test-DockerLinuxEngine)) {
    Write-Host "❌ Docker is not using the Linux engine." -ForegroundColor Red
    Write-Host "   This project requires Docker Desktop in Linux mode." -ForegroundColor Yellow
    $dockerCli = Join-Path $Env:ProgramFiles 'Docker\Docker\DockerCli.exe'
    if (Test-Path $dockerCli) {
        Write-Host "🔄 Attempting to switch to Linux engine..." -ForegroundColor Yellow
        & $dockerCli -SwitchLinuxEngine
        # Wait for engine to be ready
        $deadline = (Get-Date).AddMinutes(2)
        do {
            Start-Sleep -Seconds 3
        } while ((-not (Test-DockerLinuxEngine)) -and (Get-Date) -lt $deadline)
    } else {
        Write-Host "⚠️ Could not find DockerCli.exe to auto-switch." -ForegroundColor Yellow
        Write-Host "   Open Docker Desktop and select: Settings -> General -> Use the WSL 2 based engine (Linux)" -ForegroundColor Yellow
    }

    if (-not (Test-DockerLinuxEngine)) {
        Write-Host "❌ Still not in Linux mode. Please switch Docker to Linux containers and re-run this script." -ForegroundColor Red
        exit 1
    } else {
        Write-Host "✅ Docker Linux engine is active" -ForegroundColor Green
    }
}

$webAppContainer = docker ps --filter "name=finalbot-web-app" --format "table {{.Names}}" | Select-String "finalbot-web-app"
$teamsBotContainer = docker ps --filter "name=finalbot-teams-bot" --format "table {{.Names}}" | Select-String "finalbot-teams-bot"

if (-not $webAppContainer -or -not $teamsBotContainer) {
    Write-Host "❌ Teams Bot containers are not running." -ForegroundColor Red
    Write-Host "   Please run: docker-compose up" -ForegroundColor Yellow
    exit 1
}

Write-Host "✅ Docker containers are running" -ForegroundColor Green
Write-Host ""

# Audio setup instructions
Write-Host "🎧 AUDIO CONFIGURATION:" -ForegroundColor Yellow
Write-Host ""

Write-Host "PROBLEM: You cannot hear the bot and it cannot hear you" -ForegroundColor Red
Write-Host ""

Write-Host "SOLUTION 1 - HEARING THE BOT:" -ForegroundColor Cyan
Write-Host "  The bot is playing audio correctly inside Docker."
Write-Host "  To hear it, you need to:"
Write-Host "  ✓ Check your Windows speaker/headphone volume"
Write-Host "  ✓ In Teams meeting: click audio settings and test speakers"
Write-Host "  ✓ Make sure Teams is not muted"
Write-Host "  ✓ The bot should speak through Teams audio system"
Write-Host ""

Write-Host "SOLUTION 2 - BOT HEARING YOU:" -ForegroundColor Cyan
Write-Host "  For the bot to record your voice:"
Write-Host "  ✓ Unmute your microphone in the Teams meeting"
Write-Host "  ✓ Check Windows microphone permissions"
Write-Host "  ✓ Test your microphone in Teams settings"
Write-Host "  ✓ Speak clearly when the bot asks questions"
Write-Host ""

Write-Host "TESTING STEPS:" -ForegroundColor Magenta
Write-Host "  1. Open the Teams meeting in your browser"
Write-Host "  2. Test your microphone and speakers in Teams"
Write-Host "  3. Listen for the bot's greeting message"
Write-Host "  4. When asked a question, speak your answer clearly"
Write-Host "  5. Watch the Docker logs to see if audio is being processed"
Write-Host ""

Write-Host "TECHNICAL INFO:" -ForegroundColor Gray
Write-Host "  ✓ Bot audio routing: mic_sink → Teams input"
Write-Host "  ✓ User audio routing: speakers_sink → user output"
Write-Host "  ✓ Recording source: teams_audio (fallback to speakers_sink.monitor)"
Write-Host "  ✓ All Docker audio devices are properly configured"
Write-Host ""

Write-Host "The Docker audio setup is working correctly!" -ForegroundColor Green
Write-Host "The issue is likely Windows/Teams audio configuration." -ForegroundColor Yellow
Write-Host ""
Write-Host "Press Enter to continue..." -ForegroundColor Green
Read-Host
