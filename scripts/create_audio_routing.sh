#!/usr/bin/env bash
set -e
# Create botpipe FIFO
PIPE=/tmp/botpipe
rm -f "$PIPE"
mkfifo "$PIPE"

# Create null sinks if missing
pactl load-module module-null-sink sink_name=speakers_sink || true
pactl load-module module-null-sink sink_name=mic_sink || true

# Create pipe-source as virtual_mic (raw s16le 16k mono)
pactl load-module module-pipe-source source_name=virtual_mic file="$PIPE" format=s16le rate=16000 channels=1 || true
pactl set-default-source virtual_mic || true

pactl list sources short
echo "Audio routing created. Pipe: $PIPE"
