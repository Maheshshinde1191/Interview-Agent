#!/bin/bash
# Docker audio setup script for Teams audio capture

set -e

echo "🔧 Setting up Docker audio environment for Teams meeting..."

# Create PulseAudio directories
mkdir -p /tmp/pulse /tmp/pulse-native ~/.pulse ~/.config/pulse
chmod 777 /tmp/pulse /tmp/pulse-native ~/.pulse ~/.config/pulse

# Create enhanced PulseAudio configuration with proper Teams audio routing
cat > ~/.pulse/default.pa << 'EOF'
#!/usr/bin/pulseaudio -nF

# Load the base modules first
.include /etc/pulse/default.pa

# Create dedicated sinks for dual audio output
load-module module-null-sink sink_name=speakers_sink sink_properties=device.description="Bot_User_Audio"
load-module module-null-sink sink_name=mic_sink sink_properties=device.description="Bot_Teams_Input" 

# Optional combined sink (not set as default to avoid feedback)
load-module module-combine-sink sink_name=dual_output slaves=speakers_sink,mic_sink sink_properties=device.description="Dual_Audio_Output"

# Source to capture Teams meeting audio (Chrome output goes to speakers_sink)
load-module module-remap-source master=speakers_sink.monitor source_name=teams_audio source_properties=device.description="Teams_Meeting_Audio"

# Virtual mic exposed to Chrome; we'll feed it by playing TTS into mic_sink
load-module module-remap-source master=mic_sink.monitor source_name=virtual_mic source_properties=device.description="Virtual_Microphone"

# Set defaults (avoid feedback):
# - Default output sink for Chrome playback: speakers_sink
# - Default input source (microphone) for Chrome: virtual_mic
set-default-sink speakers_sink
set-default-source virtual_mic
EOF

# Create PulseAudio daemon config for better audio quality
cat > ~/.pulse/daemon.conf << 'EOF'
# High quality audio settings
default-sample-format = s16le
default-sample-rate = 44100
default-sample-channels = 2

# Low latency settings
default-fragments = 2
default-fragment-size-msec = 5

# Daemon behavior
exit-idle-time = -1
flat-volumes = no
enable-shm = yes
high-priority = yes
nice-level = -11
realtime-scheduling = no
EOF

# Create client config
cat > ~/.pulse/client.conf << 'EOF'
# Client configuration for reliable connection
autospawn = yes
daemon-binary = /usr/bin/pulseaudio
extra-arguments = --log-target=syslog
EOF

# Legacy compatibility
cat > /tmp/pulse/default.pa << 'EOF'
#!/usr/bin/pulseaudio -nF

# Load core modules
load-module module-native-protocol-unix auth-anonymous=1 socket=/tmp/pulse-native
load-module module-null-sink sink_name=speakers_sink format=s16le rate=44100 channels=2
load-module module-null-sink sink_name=mic_sink format=s16le rate=16000 channels=1
load-module module-virtual-source source_name=virtual_mic master=mic_sink.monitor
load-module module-remap-source master=speakers_sink.monitor source_name=teams_audio

# Set default devices
set-default-sink speakers_sink
set-default-source virtual_mic
EOF

echo "✅ Docker audio setup completed with dual routing"
