# AI Teams Interview Bot

## Quick Navigation
<details>
<summary>Expand TOC</summary>

- [Overview](#overview)
- [High-Level Flow](#high-level-flow)
- [Repository Structure](#repository-structure)
- [Environment & Configuration](#environment--configuration)
  - [Required Environment Variables](#required-environment-variables)
  - [Example .env](#example-env)
- [Local Development](#local-development)
- [Docker (Production Style)](#docker-production-style)
- [Runtime Outputs](#runtime-outputs)
- [Key Scripts](#key-scripts)
- [Safety & Security](#safety--security)
- [Troubleshooting](#troubleshooting)
- [License](#license)
- [Appendix](#appendix)
  - [Web / ACS Integration](#web--acs-integration)
  - [Azure Speech Integration](#azure-speech-integration)
  - [Booking ID Usage (Real vs Mock)](#booking-id-usage-real-vs-mock)
  - [PDF Report Generation (Mock Mode)](#pdf-report-generation-mock-mode)
  - [Audio Injection System](#audio-injection-system)
  - [Secure Configuration System (Summary)](#secure-configuration-system-summary)
  - [Operational Tips](#operational-tips)
  - [Future Enhancements (Not Yet Implemented)](#future-enhancements-not-yet-implemented)
</details>

## Overview
An automated interview orchestration bot that joins a Microsoft Teams meeting, asks technical questions, captures candidate spoken answers (STT), evaluates them with AI, generates feedback & scoring, and produces a structured PDF + final hiring recommendation. It integrates:
- **Azure Speech Services** (STT + TTS) or ElevenLabs (optional) for audio
- **Groq / Azure OpenAI / OpenAI** for semantic evaluation & feedback help
- **InterviewNinja API** for booking, question, feedback and final evaluation lifecycle
- **Azure Communication Services (ACS)** + lightweight web UI for meeting automation support
- **Headless Chromium + Selenium** to control Teams meeting flow

The system is production-ready with a secure, template-driven configuration process.

## High-Level Flow
1. Load configuration: `config.json` template -> environment variable substitution via `scripts/generate_config.py`.
2. Start container: `scripts/run.sh` initializes PulseAudio, Xvfb, virtual sinks/sources.
3. Fetch booking (mock or real) from InterviewNinja API.
4. Launch headless Teams meeting (Selenium + Chromium) and optionally chat.
5. For each question:
   - Convert question text to audio (Azure TTS or ElevenLabs)
   - Play audio into virtual meeting speakers
   - Listen to candidate answer via virtual mic (Azure STT / Whisper optional)
   - Evaluate semantics + keyword coverage (Diff similarity + AI model)
   - Submit per-question feedback to InterviewNinja API  
6. After all questions: aggregate scoring, determine final recommendation (MUST_HIRE / HIRE / KNOWLEDGE_GAP / REJECT).
7. Generate PDF report containing decision + detailed feedback.
8. Cleanup browser, audio devices.

## Interactive Features

### Chat-Based Wait Commands
The bot supports interactive wait commands through Teams chat during interviews:

- **Usage**: Participants can send messages like "wait for 2 minutes" or "wait 5 mins"
- **Response**: Bot replies "Sure, will wait for X minutes" via text-to-speech
- **Behavior**: Interview pauses for the requested duration, then automatically resumes
- **Maximum Wait**: Configurable limit (default: 3 minutes) prevents excessive delays
- **Duplicate Prevention**: Robust handling of web app sending same message 3-4 times
- **Pattern Recognition**: Supports various formats:
  - "wait for X minutes/mins"
  - "wait X min/mins" 
  - "please wait X minutes"
  - "hold for X mins"
  - Case-insensitive matching

 

## Repository Structure
```
.
├─ Dockerfile
├─ docker-compose.prod.yml
├─ requirements.txt
├─ config.json                # Template with ${VAR} placeholders
├─ .env.template              # Example environment file
├─ README.md
├─ src/
│  ├─ teams_bot.py
│  ├─ interview_api.py
│  ├─ answer_evaluator.py
│  ├─ ai_evaluator.py
│  ├─ pdf_generator.py
│  ├─ interview_orchestrator.py
│  └─ azure_speech_service.py
├─ scripts/
│  ├─ run.sh                  # Container entrypoint
│  └─ generate_config.py      # Substitutes env vars into config.json
└─ web/                       # Front-end (served separately, optional assist UI)
```

## Environment & Configuration
Configuration uses `${VARIABLE}` placeholders inside `config.json` which are replaced at runtime. Provide values via `.env`.

### Required Environment Variables
| Category | Variable | Description |
|----------|----------|-------------|
| ElevenLabs | ELEVENLABS_API_KEY | (Optional if only Azure TTS) ElevenLabs API key |
| ElevenLabs | ELEVENLABS_VOICE_ID | Voice ID for ElevenLabs |
| Groq | GROQ_API_KEY | Groq API key for LLM evaluation (optional if using Azure/OpenAI) |
| Interview API | API_BASE_URL | Base URL of InterviewNinja API |
| Interview API | API_COOKIE_JSESSIONID | Session / auth token for InterviewNinja |
| ACS | ACS_CONNECTION_STRING | Azure Communication Services connection string |
| ACS | ACS_ENDPOINT | ACS endpoint URL |
| ACS | ACS_CALLBACK_URI | Public callback endpoint for ACS events |
| Azure AD | AZURE_AD_CLIENT_ID | Application Client ID |
| Azure AD | AZURE_AD_CLIENT_SECRET | Client secret |
| Azure AD | AZURE_AD_TENANT_ID | Tenant ID |
| Graph | GRAPH_API_CALLBACK_URI | Callback for Graph API events |
| Teams Bot | TEAMS_BOT_CALLBACK_URI | Public callback for Teams bot events |
| Speech | AZURE_SPEECH_KEY | Azure Speech subscription key |
| Speech | AZURE_SPEECH_REGION | Azure Speech region (e.g. centralindia) |
| Speech | AZURE_TTS_VOICE | Azure TTS voice (e.g. en-IN-AartiIndicNeural) |
| Speech | AZURE_STT_LANGUAGE | Azure STT locale (e.g. en-IN) |
| Azure OpenAI | AZURE_OPENAI_API_KEY | Azure OpenAI key |
| Azure OpenAI | AZURE_OPENAI_ENDPOINT | Endpoint URL |
| Azure OpenAI | AZURE_OPENAI_DEPLOYMENT_NAME | Deployment name (e.g. gpt-35-turbo) |
| OpenAI | OPENAI_API_KEY | OpenAI key (if using standard OpenAI) |
| OpenAI | OPENAI_ENDPOINT | Optional custom endpoint / Azure variant |
| OpenAI | OPENAI_DEPLOYMENT_NAME | Model/Deployment ID |
| Logging | LOG_LEVEL | INFO / DEBUG |
| Logging | APP_INSIGHTS_KEY | (Optional) Azure App Insights key |
| Optional | BOOKING_ID | Force a specific booking instead of mock / dynamic |

### Example `.env`
```
ELEVENLABS_API_KEY=sk_...
ELEVENLABS_VOICE_ID=voice_123
GROQ_API_KEY=gsk_...
API_BASE_URL=https://preview.interviewninja.app/api
API_COOKIE_JSESSIONID=abcd1234
ACS_CONNECTION_STRING=endpoint=...
ACS_ENDPOINT=https://your-acs-host.communication.azure.com
ACS_CALLBACK_URI=https://your-tunnel-domain.ngrok-free.app/api/acs/events
AZURE_AD_CLIENT_ID=xxxx
AZURE_AD_CLIENT_SECRET=yyyy
AZURE_AD_TENANT_ID=zzzz
GRAPH_API_CALLBACK_URI=https://your-tunnel-domain.ngrok-free.app/api/calls/events
TEAMS_BOT_CALLBACK_URI=https://your-tunnel-domain.ngrok-free.app/api/teams/events
AZURE_SPEECH_KEY=your_speech_key
AZURE_SPEECH_REGION=centralindia
AZURE_TTS_VOICE=en-IN-AartiIndicNeural
AZURE_STT_LANGUAGE=en-IN
AZURE_OPENAI_API_KEY=...
AZURE_OPENAI_ENDPOINT=https://your-aoai-endpoint/
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-35-turbo
OPENAI_API_KEY=...
OPENAI_ENDPOINT=https://your-openai-endpoint/
OPENAI_DEPLOYMENT_NAME=gpt-4o
LOG_LEVEL=INFO
APP_INSIGHTS_KEY=...
BOOKING_ID=
```

## Local Development
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/generate_config.py
python src/teams_bot.py  # Uses mock data if BOOKING_ID unset
```

## Docker (Production Style)
```bash
# Build
docker build -t teams-interview-bot .

# Run with .env
docker run -it --rm --privileged --shm-size=2g \
  -v $(pwd)/logs:/app/logs \
  -v $(pwd)/result:/app/result \
  --env-file .env \
  teams-interview-bot
```
Or via compose:
```bash
docker-compose -f docker-compose.prod.yml up --build -d
docker-compose -f docker-compose.prod.yml logs -f teams-bot
```

## Runtime Outputs
- `logs/` (container mapped) – operational logs
- `result/` – PDF reports & evaluation artifacts
- Audio temp data lives inside container ephemeral storage

## Key Scripts
| Script | Purpose |
|--------|---------|
| `scripts/generate_config.py` | Substitutes env vars into `config.json` |
| `scripts/run.sh` | Orchestrates container startup, audio, meeting, bot launch |

## Safety & Security
- Secrets only in `.env` (never commit)
- Template `config.json` safe for version control
- Read-only mounting of `.env` recommended in production
- No credentials baked into image layers

## Troubleshooting
| Issue | Fix |
|-------|-----|
| Azure Speech error | Verify AZURE_SPEECH_KEY / REGION values |
| No audio / TTS hangs | Ensure `--shm-size=2g` and `--privileged` used |
| Meeting not joined | Validate Teams meeting link & network reachability |
| Env vars not substituted | Confirm `${VAR}` format & presence in `.env` |

## License
Internal / Proprietary (add actual license or usage note here).

---

## Appendix

### Web / ACS Integration
The bot can join meetings via a lightweight Vite web application that uses Azure Communication Services (ACS) instead of directly automating the native Teams UI. Flow:
```
Bot (teams_bot.py) -> Vite Web App (http://localhost:5174) -> Teams Meeting (ACS SDK)
```
Key points:
- Dynamic injection of ACS token + meeting link (from booking or config) into `web/config/config.json`.
- Auto-join support (`autoJoin: true`).
- Headless Chromium launched with audio capture / playback flags.
- Backward compatible: interview logic, audio pipeline, evaluation unchanged.

Minimal required config entries:
```jsonc
{
  "web_app_url": "http://localhost:5174",
  "web_Config": { "ACS_CONNECTION_STRING": "${ACS_CONNECTION_STRING}", "autoJoin": true }
}
```

### Azure Speech Integration
Azure Speech replaces local Whisper (STT) and acts as primary TTS provider.
Highlights:
- Unified wrapper `azure_speech_service.py` (methods: `speak_text`, `transcribe_audio`).
- Fallback chain for TTS: Azure Speech → ElevenLabs → gTTS.
- Language code mapping (e.g. `en`→`en-US`).
- Performance: lower latency vs. local Whisper; higher quality neural voices.
- Reliability: cloud service + health checks at startup.

Config section example:
```jsonc
"speech": {
  "subscription_key": "${AZURE_SPEECH_KEY}",
  "service_region": "${AZURE_SPEECH_REGION}",
  "tts_voice": "${AZURE_TTS_VOICE}",
  "stt_language": "${AZURE_STT_LANGUAGE}",
  "audio_format": "riff-16khz-16bit-mono-pcm"
}
```

### Booking ID Usage (Real vs Mock)
Behavior depends on presence of `BOOKING_ID` env var (or CLI arg if implemented):
- With `BOOKING_ID`: Fetch real booking (questions, candidate, meeting link) from API.
- Without: Use mock booking & sample questions; enables faster local iteration.

Docker example (real booking):
```bash
BOOKING_ID=<uuid> docker-compose -f docker-compose.prod.yml up -d
```

### PDF Report Generation (Mock Mode)
When `use_mock_data=true`, a PDF report + JSON snapshot are produced in `result/` after interview completion.
Report includes: decision (first), per-question feedback, scores, summary, final recommendation.
File names:
```
interview_report_<Candidate>_<timestamp>.pdf
interview_data_<timestamp>.json
```
Disable in production by setting `use_mock_data=false`.

### Audio Injection System
Virtual microphone injection eliminates click artifacts:
Components:
1. PulseAudio null sinks + `module-pipe-source` providing `virtual_mic`.
2. FFmpeg streams 16kHz mono PCM into FIFO pipe (`/tmp/botpipe`).
3. Fallback to legacy playback if injection fails.
Benefits: lower latency, cleaner audio, automatic fallback, transparent to rest of bot.

Key runtime steps (simplified):
```
ensure_pipe -> generate TTS wav/pcm -> ffmpeg pipe into /tmp/botpipe -> Chrome captures virtual_mic
```

### Secure Configuration System (Summary)
Template + env substitution design:
- `config.json` in repo contains `${VAR}` placeholders (safe to commit).
- `scripts/generate_config.py` loads file with BOM-tolerant `utf-8-sig`, substitutes, validates JSON.
- `.env` supplies secrets (not committed); `.env.template` documents required vars.
Advantages: no secrets in image layers, easy rotation, environment-specific runtime values.

### Operational Tips
- If Azure Speech errors: confirm region, key, and network egress.
- If web auto-join fails: open the web URL manually and inspect console logs.
- If audio injection silent: list sources `pactl list sources short` and ensure `virtual_mic` is default.
- If env vars not substituted: run `python scripts/generate_config.py` and search for `${`.

 

---
Consolidated from prior auxiliary markdown guides (Azure Speech, Audio Injection, Booking ID, PDF Generation, Secure Config, Web Integration). Those standalone files were removed to keep documentation single-sourced.
