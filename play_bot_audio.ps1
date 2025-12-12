# PowerShell script to play bot audio files as they are created
# This will continuously monitor the audio_output folder and play new files

param(
    [switch]$Continuous = $true
)

$audioDir = ".\audio_output"
$playedFiles = @{}

Write-Host "🎵 Bot Audio Player Started" -ForegroundColor Green
Write-Host "📁 Monitoring: $audioDir" -ForegroundColor Cyan
Write-Host "💡 Press Ctrl+C to stop" -ForegroundColor Yellow
Write-Host ""

if (-not (Test-Path $audioDir)) {
    Write-Host "❌ Audio directory not found: $audioDir" -ForegroundColor Red
    exit 1
}

while ($Continuous) {
    try {
        $audioFiles = Get-ChildItem -Path $audioDir -Filter "*.wav" | Sort-Object CreationTime
        
        foreach ($file in $audioFiles) {
            if (-not $playedFiles.ContainsKey($file.Name)) {
                Write-Host "🔊 Playing: $($file.Name)" -ForegroundColor Green
                
                # Try different audio players
                $played = $false
                
                # Try Windows Media Player
                if (-not $played -and (Get-Command "wmplayer.exe" -ErrorAction SilentlyContinue)) {
                    try {
                        Start-Process "wmplayer.exe" -ArgumentList $file.FullName -Wait
                        $played = $true
                    } catch {
                        Write-Host "⚠️ Windows Media Player failed" -ForegroundColor Yellow
                    }
                }
                
                # Try VLC
                if (-not $played -and (Get-Command "vlc.exe" -ErrorAction SilentlyContinue)) {
                    try {
                        Start-Process "vlc.exe" -ArgumentList "--play-and-exit", $file.FullName -Wait
                        $played = $true
                    } catch {
                        Write-Host "⚠️ VLC failed" -ForegroundColor Yellow
                    }
                }
                
                # Try PowerShell with SoundPlayer
                if (-not $played) {
                    try {
                        Add-Type -AssemblyName System.Windows.Forms
                        $player = New-Object System.Media.SoundPlayer
                        $player.SoundLocation = $file.FullName
                        $player.PlaySync()
                        $played = $true
                    } catch {
                        Write-Host "⚠️ SoundPlayer failed: $($_.Exception.Message)" -ForegroundColor Yellow
                    }
                }
                
                if ($played) {
                    $playedFiles[$file.Name] = $true
                    Write-Host "✅ Played: $($file.Name)" -ForegroundColor Green
                } else {
                    Write-Host "❌ Could not play: $($file.Name)" -ForegroundColor Red
                }
            }
        }
        
        Start-Sleep -Seconds 1
    }
    catch {
        Write-Host "❌ Error: $($_.Exception.Message)" -ForegroundColor Red
        Start-Sleep -Seconds 2
    }
}
