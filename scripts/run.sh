#!/usr/bin/env bash
set -euo pipefail

echo "🚀 Starting Teams Bot in Docker..."

# --- Generate configuration from template ---
echo "🔧 Generating configuration from template..."
python3 scripts/generate_config.py

if [ ! -f "config.json" ]; then
    echo "❌ Failed to generate config.json from template"
    exit 1
fi

echo "✅ Configuration generated successfully"

# --- Docker-specific setup ---
echo "🔧 Setting up Docker environment..."

# Wait for web app to be ready
echo "⏳ Waiting for web application to be ready..."
for i in {1..30}; do
  if curl -f -s http://localhost:5174 >/dev/null 2>&1; then
    echo "✅ Web application is ready!"
    break
  fi
  echo "   Attempt $i/30 - waiting for web app..."
  sleep 2
done

# --- start PulseAudio (per-user) ---
echo "🔊 Starting PulseAudio..."

# Create PulseAudio directories
mkdir -p ~/.pulse ~/.config/pulse /tmp/pulse-runtime
export XDG_RUNTIME_DIR=/tmp/pulse-runtime
export PULSE_RUNTIME_PATH=/tmp/pulse-runtime/pulse

# Try to start PulseAudio daemon
pulseaudio --kill >/dev/null 2>&1 || true
sleep 1

# Start PulseAudio in foreground mode first, then daemon mode
pulseaudio --check -v >/dev/null 2>&1 || {
  echo "Starting PulseAudio daemon..."
  pulseaudio -D --exit-idle-time=-1 --realtime=false --system=false --disallow-exit --log-level=notice || {
    echo "🔄 Trying alternative PulseAudio startup..."
    # Alternative: start in foreground briefly then background
    timeout 3 pulseaudio --realtime=false --system=false --log-level=notice >/dev/null 2>&1 &
    sleep 2
  }
}

# Wait for PulseAudio to become ready
PULSE_READY=false
for i in {1..10}; do
  if pactl info >/dev/null 2>&1; then
    PULSE_READY=true
    echo "✅ PulseAudio is ready"
    break
  fi
  echo "   Waiting for PulseAudio... ($i/10)"
  sleep 1
done

if [ "$PULSE_READY" = "false" ]; then
  echo "⚠️ PulseAudio failed to start - audio recording may not work"
fi

# Export actual server string so all tools use the same PulseAudio server
if pactl info >/dev/null 2>&1; then
  SRV=$(pactl info 2>/dev/null | awk -F": " '/Server String/ {print $2}')
  if [ -n "$SRV" ]; then
    export PULSE_SERVER="$SRV"
    echo "PULSE_SERVER=$PULSE_SERVER"
  fi
fi

# --- create enhanced virtual audio setup with dual output and teams_audio ---
echo "🎤 Setting up virtual audio devices..."

if pactl info >/dev/null 2>&1; then
  # Load enhanced audio modules with better error handling
  echo "Loading speakers sink..."
  SPEAKERS_MODULE=$(pactl load-module module-null-sink sink_name=speakers_sink sink_properties=device.description="Bot_User_Audio" 2>/dev/null || echo "")
  
  echo "Loading mic sink..."
  MIC_MODULE=$(pactl load-module module-null-sink sink_name=mic_sink sink_properties=device.description="Bot_Teams_Input" 2>/dev/null || echo "")
  
  # Create combined sink for simultaneous output to both destinations
  echo "Loading dual output..."
  DUAL_MODULE=$(pactl load-module module-combine-sink sink_name=dual_output slaves=speakers_sink,mic_sink sink_properties=device.description="Dual_Audio_Output" 2>/dev/null || echo "")
  
  # Create teams_audio source that monitors speakers_sink for better isolation
  echo "Loading teams_audio source..."
  TEAMS_AUDIO_MODULE=$(pactl load-module module-remap-source master=speakers_sink.monitor source_name=teams_audio source_properties=device.description="Teams_Audio_Capture" 2>/dev/null || echo "")
  
  echo "Loading virtual mic source..."
  VIRTUAL_MIC_MODULE=$(pactl load-module module-remap-source master=mic_sink.monitor source_name=virtual_mic source_properties=device.description="Virtual_Microphone" 2>/dev/null || echo "")

  # Do NOT loop teams_audio back into mic_sink to avoid echo/feedback
  echo "Skipping loopback to prevent echo"

  # Set defaults (use speakers_sink for Chrome output, virtual_mic for Chrome input)
  echo "Setting default audio devices..."
  pactl set-default-sink speakers_sink 2>/dev/null || echo "⚠️ Could not set default sink"
  pactl set-default-source virtual_mic 2>/dev/null || echo "⚠️ Could not set default source"
  
  echo "✅ Virtual audio devices configured"
else
  echo "❌ PulseAudio not available - skipping virtual audio setup"
fi
# Ensure tools use the speakers sink by default (optional)
export PULSE_SINK=speakers_sink

# --- start Xvfb for headless GUI ---
echo "🖥 Starting Xvfb on :99..."
Xvfb :99 -screen 0 1280x900x24 -nolisten tcp -ac >/dev/null 2>&1 &
sleep 2

# Optional: log devices for debugging
echo "=== PulseAudio Status ==="
if pactl info >/dev/null 2>&1; then
  echo "✅ PulseAudio is running"
  echo "=== PulseAudio sinks ==="
  pactl list short sinks || echo "No sinks available"
  echo "=== PulseAudio sources ==="
  pactl list short sources || echo "No sources available"
  echo "=== Default devices ==="
  echo "Default sink: $(pactl get-default-sink 2>/dev/null || echo 'none')"
  echo "Default source: $(pactl get-default-source 2>/dev/null || echo 'none')"
else
  echo "❌ PulseAudio is not running"
  echo "=== PulseAudio sinks ==="
  echo "Connection failure: Connection refused"
  echo "pa_context_connect() failed: Connection refused"
  echo "=== PulseAudio sources ==="
  echo "Connection failure: Connection refused"
  echo "pa_context_connect() failed: Connection refused"
fi

# Test web app connectivity
echo "🌐 Testing web app connectivity..."
curl -f http://localhost:5174 >/dev/null && echo "✅ Web app accessible" || echo "❌ Web app not accessible"

# --- Run bot ---
echo "🤖 Launching Teams bot..."

# Prepare command line arguments based on environment variables
PYTHON_ARGS=""
if [ -n "${BOOKING_ID:-}" ]; then
  echo "🆔 Using booking ID: $BOOKING_ID"
  PYTHON_ARGS="--bookingId $BOOKING_ID"
  exec python /app/src/teams_bot.py $PYTHON_ARGS
else
  echo "🎭 No booking ID provided, using mock data"
  exec python /app/src/teams_bot.py
fi
