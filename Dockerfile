FROM python:3.11-slim AS base

ENV DEBIAN_FRONTEND=noninteractive
ENV XDG_RUNTIME_DIR=/tmp/runtime
ENV MPLCONFIGDIR=/tmp/mpl
ENV DISPLAY=:99
ENV PULSE_RUNTIME_PATH=/tmp/runtime/pulse

RUN mkdir -p /tmp/runtime /app /app/logs /tmp/runtime/pulse && chmod 777 /tmp/runtime /app /app/logs /tmp/runtime/pulse

# System deps: Chromium, chromedriver, PulseAudio, Xvfb, ffmpeg, PortAudio, fonts
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends \
    chromium chromium-driver \
    pulseaudio pulseaudio-utils alsa-utils procps \
    xvfb \
    ffmpeg \
    fonts-dejavu fonts-liberation \
    libnss3 libatk-bridge2.0-0 libgtk-3-0 libxss1 libasound2 \
    libgbm1 libxkbcommon0 \
    ca-certificates curl \
 && apt-get purge -y --auto-remove \
 && rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*

# Python deps
COPY requirements.txt /app/requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /app/requirements.txt

# Add application source and scripts
COPY src /app/src
COPY azure_speech_service.py /app/src/azure_speech_service.py
COPY config.json /app/config.json
COPY scripts /app/scripts

ENV PYTHONPATH="/app/src:${PYTHONPATH}"

WORKDIR /app
RUN chmod +x /app/scripts/run.sh

## Create directories and non-root user
RUN mkdir -p /app/result && \
    useradd -m -u 10001 bot && \
    chown -R bot:bot /app /tmp/runtime

USER bot

ENTRYPOINT ["/app/scripts/run.sh"]
