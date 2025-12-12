import os
import json
import time
import logging
import tempfile
import numpy as np
import subprocess
import shlex
import argparse
from pathlib import Path
from dotenv import load_dotenv
import threading
import requests
from subprocess import Popen
# Using Azure Speech Services only

# Azure Speech Services import
from azure_speech_service import AzureSpeechService

# --- Parse command line arguments ---
parser = argparse.ArgumentParser(description='Teams Interview Bot')
parser.add_argument('--bookingId', type=str, help='Booking ID to use for interview session')
parser.add_argument('test_mode', nargs='?', help='Test mode: "test-wait" for wait command testing')
args = parser.parse_args()

# --- Load environment variables (minimal) ---
load_dotenv()

# --- Load config.json ---
with open("config.json", "r") as f:
    config = json.load(f)

# Extract settings from config
BOT_SETTINGS = config.get("bot_settings", {})
BOT_CONFIG = config.get("bot", {})
AUDIO_SETTINGS = config.get("audio_settings", {})
WHISPER_SETTINGS = config.get("whisper_settings", {})

# Setup logging with level from config
LOG_LEVEL = BOT_SETTINGS.get("log_level", "INFO").upper()
logging.basicConfig(level=LOG_LEVEL, format="[%(asctime)s] %(levelname)s: %(message)s")
logger = logging.getLogger("TeamsBot")

# Error logger
error_logger = logging.getLogger("TeamsBot.Errors")
error_handler = logging.FileHandler("logs/errors.log")
error_handler.setLevel(logging.ERROR)
error_handler.setFormatter(logging.Formatter("[%(asctime)s] ERROR: %(message)s"))
error_logger.addHandler(error_handler)

# Interview orchestrator for automated interview flow
from interview_orchestrator import InterviewOrchestrator

# Initialize interview orchestrator with booking ID if provided
# Check config.json for use_mock_data setting, but allow bookingId to override
config_use_mock = config.get("use_mock_data", False)

if config_use_mock:
    # Config says use mock data -> always use mock for everything
    use_mock = True
    mock_booking_only = False
    logger.info("🎭 Using mock data (config use_mock_data=true)")
elif args.bookingId:
    # BookingId provided -> use real APIs for everything
    use_mock = False
    mock_booking_only = False
    logger.info(f"🆔 Using provided booking ID: {args.bookingId} - all APIs will be real")
else:
    # No bookingId AND use_mock_data=false -> mock only booking, rest real APIs  
    use_mock = False
    mock_booking_only = True
    logger.info("🔗 No booking ID provided and use_mock_data=false - will mock booking only, other APIs real")

interview_orchestrator = InterviewOrchestrator(
    use_mock=use_mock, 
    booking_id=args.bookingId,
    mock_booking_only=mock_booking_only if 'mock_booking_only' in locals() else False
)

# Configuration variables
ENABLE_CHAT = config.get("enable_chat", False)

# Get ACS details from main config.json (prefer connection string)
WEB_CFG = config.get("web_Config", {})
ACS_CONNECTION_STRING = WEB_CFG.get("ACS_CONNECTION_STRING")
if ACS_CONNECTION_STRING:
    logger.info("🔑 ACS connection string loaded from config")
else:
    logger.warning("⚠️ No ACS connection string found in config.json web_Config section")

# Fetch meeting URL dynamically from booking
try:
    MEETING_URL, booking_data = interview_orchestrator.fetch_booking_and_meeting_link()
    logger.info(f"🔗 Using meeting URL from booking: {MEETING_URL[:50]}...")
except Exception as e:
    logger.error(f"Failed to fetch booking data: {e}")
    error_logger.error(f"Booking fetch failed: {e}")
    
    # If booking API fails, switch to mock mode automatically
    logger.info("🔄 Switching to mock mode due to booking API failure...")
    interview_orchestrator = InterviewOrchestrator(use_mock=True, booking_id=None)
    try:
        MEETING_URL, booking_data = interview_orchestrator.fetch_booking_and_meeting_link()
        logger.info(f"🎭 Using mock meeting URL: {MEETING_URL[:50]}...")
    except Exception as e2:
        logger.error(f"❌ Mock mode also failed: {e2}")
        MEETING_URL = None

# Web application URL (can be configured via environment or config)
WEB_APP_URL = os.getenv("WEB_APP_URL", config.get("web_app_url", "http://localhost:5174"))

GREETING_TEXT = config.get("greeting_text", "Hello, I am your interview assistant and will be conducting today's technical interview.")
LEAVE_AFTER_SECONDS = int(config.get("leave_after_seconds", 1800))  # 30 minutes for interview

# --- Bot settings from config ---
BOT_NAME = BOT_SETTINGS.get("name", "TeamsBot")
SELENIUM_BROWSER = BOT_SETTINGS.get("selenium_browser", "chrome")

# --- Initialize Azure Speech Services ---
logger.info("🔧 Initializing Azure Speech Services...")
azure_speech = AzureSpeechService(config)

# Test Azure Speech Services connection
if not azure_speech.test_connection():
    logger.warning("⚠️ Azure Speech Services connection test failed - some features may not work")

# --- Azure-only; no ElevenLabs/gTTS fallbacks ---

# --- Selenium Setup ---
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

options = Options()
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--disable-gpu")
options.add_argument("--disable-infobars")
options.add_argument("--disable-extensions")
options.add_argument("--disable-background-timer-throttling")
options.add_argument("--disable-backgrounding-occluded-windows")
options.add_argument("--disable-renderer-backgrounding")
options.add_argument("--disable-features=TranslateUI")
options.add_argument("--disable-ipc-flooding-protection")
options.add_argument("--window-size=1280,720")
# Fix for Windows Chrome headless issues
options.add_argument("--headless=new")
options.add_argument("--disable-logging")
options.add_argument("--disable-web-security")
options.add_argument("--disable-features=VizDisplayCompositor")
options.add_argument("--ignore-certificate-errors")
options.add_argument("--ignore-ssl-errors")
options.add_argument("--ignore-certificate-errors-spki-list")
options.add_argument("--allow-running-insecure-content")
options.add_argument("--disable-web-security")
options.add_argument("--remote-debugging-port=9222")
# Create unique user data directory to avoid conflicts
import uuid
unique_profile_name = f"chrome_profile_{int(time.time())}_{str(uuid.uuid4())[:8]}"
chrome_profile_dir = Path.cwd() / "logs" / unique_profile_name
chrome_profile_dir.mkdir(parents=True, exist_ok=True)
options.add_argument("--user-data-dir=" + str(chrome_profile_dir))
options.add_argument("--use-fake-ui-for-media-stream")  # Allow mic access without prompts
# options.add_argument("--use-fake-device-for-media-stream")  # Use fake audio devices
# Audio device arguments - Use regular mic for input, isolated bot_mic for TTS output
options.add_argument("--alsa-output-device=speakers_sink")
# Let Chrome use PulseAudio defaults for input (virtual_mic), do not override here
options.add_argument("--force-device-scale-factor=1")
options.add_argument("--disable-features=MediaFoundationClearKeyCdm")
options.add_argument("--allow-running-insecure-content")
options.add_argument("--autoplay-policy=no-user-gesture-required")  # Allow autoplay
# Grant mic, block camera; disable notifications
prefs = {
    "profile.default_content_setting_values.media_stream_mic": 1,
    "profile.default_content_setting_values.media_stream_camera": 2,
    "profile.default_content_setting_values.notifications": 2,
    "profile.managed_default_content_settings.media_stream_mic": 1,
    "profile.managed_default_content_settings.media_stream_camera": 2,
}
options.add_experimental_option("prefs", prefs)

try:
    driver = webdriver.Chrome(options=options)
    logger.info("✅ Chrome driver initialized successfully")
except Exception as e:
    logger.error(f"❌ Failed to initialize Chrome driver: {e}")
    logger.info("🔄 Trying with non-headless mode for debugging...")
    # Fallback: try without headless mode for debugging
    options_fallback = Options()
    options_fallback.add_argument("--no-sandbox")
    options_fallback.add_argument("--disable-dev-shm-usage")
    options_fallback.add_argument("--window-size=1280,720")
    options_fallback.add_argument("--ignore-certificate-errors")
    options_fallback.add_argument("--ignore-ssl-errors")
    options_fallback.add_argument("--ignore-certificate-errors-spki-list")
    options_fallback.add_argument("--allow-running-insecure-content")
    options_fallback.add_argument("--disable-web-security")
    # Use the same unique profile directory for fallback
    options_fallback.add_argument("--user-data-dir=" + str(chrome_profile_dir))
    options_fallback.add_experimental_option("prefs", prefs)
    try:
        driver = webdriver.Chrome(options=options_fallback)
        logger.info("✅ Chrome driver initialized in non-headless mode")
    except Exception as e2:
        logger.error(f"❌ Chrome driver failed completely: {e2}")
        logger.error("Please ensure Chrome and ChromeDriver are properly installed")
        exit(1)

# --- Virtual Mic Pipe Injection Functions ---

def ensure_pipe_and_source(pipe_path="/tmp/botpipe", rate=16000, channels=1):
    """
    Ensure FIFO exists and module-pipe-source is loaded as 'virtual_mic'.
    Creates isolated audio routing to prevent echo/feedback.
    Returns True if successful.
    """
    try:
        # create fifo if missing
        fifo = Path(pipe_path)
        if not fifo.exists():
            try:
                fifo.unlink()
            except Exception:
                pass
            os.mkfifo(pipe_path, 0o666)

        # Check for existing source
        out = subprocess.run(["pactl", "list", "sources", "short"], capture_output=True, text=True)
        if "bot_mic" not in out.stdout:
            # Load null sinks if missing (optional)
            # Create a null sink for speakers if not present
            sinks_out = subprocess.run(["pactl", "list", "sinks", "short"], capture_output=True, text=True)
            if "speakers_sink" not in sinks_out.stdout:
                subprocess.run(["pactl", "load-module", "module-null-sink", "sink_name=speakers_sink"], check=False)

            if "mic_sink" not in sinks_out.stdout:
                subprocess.run(["pactl", "load-module", "module-null-sink", "sink_name=mic_sink"], check=False)

            # Create isolated bot microphone that only receives our pipe input
            subprocess.run([
                "pactl", "load-module",
                "module-pipe-source",
                f"source_name=bot_mic",
                f"file={pipe_path}",
                f"format=s16le",
                f"rate={rate}",
                f"channels={channels}"
            ], check=True)
            
            # DON'T set as default - let Chrome use the regular microphone for user input
            # The bot will specifically target bot_mic for its TTS output
            logger.info("✅ Created isolated bot_mic source (not setting as default)")
        return True
    except Exception as e:
        logger.warning(f"Could not ensure bot_mic pipe: {e}")
        return False

def inject_to_virtual_mic(wav_path: Path, pipe_path="/tmp/botpipe", rate=16000):
    """
    Convert wav_path to s16le raw audio and stream into pipe_path non-blocking.
    Returns True on success.
    """
    try:
        ok = ensure_pipe_and_source(pipe_path=pipe_path, rate=rate, channels=1)
        if not ok:
            logger.warning("⚠️ ensure_pipe_and_source failed")
            return False

        # Compose ffmpeg -> pipe command. Use -re for real-time behaviour.
        cmd = (
            f"ffmpeg -hide_banner -loglevel warning -re -i {shlex.quote(str(wav_path))} "
            f"-ac 1 -ar {rate} -f s16le - | cat > {shlex.quote(pipe_path)}"
        )
        # Fire-and-forget process; it will write the PCM to the pipe where PulseAudio reads it.
        Popen(cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        logger.info(f"🎯 Injecting {wav_path.name} into virtual mic pipe ({pipe_path})")
        return True
    except Exception as e:
        logger.error(f"❌ inject_to_virtual_mic failed: {e}")
        return False

# --- Health Check Functions ---
def check_speech_services():
    """Check Azure Speech Services availability"""
    try:
        if azure_speech.test_connection():
            logger.info("✅ Azure Speech Services are available")
            return True
    except Exception as e:
        logger.warning(f"⚠️ Azure Speech Services error: {e}")
    return False

# Alias for backward compatibility
def check_elevenlabs_api():
    """Deprecated: ElevenLabs removed"""
    return False

def check_pulseaudio_sources():
    """Check if required PulseAudio sources are available"""
    try:
        result = subprocess.run(["pactl", "list", "sources", "short"], 
                              capture_output=True, text=True, timeout=5)
        sources = result.stdout
        
        # Updated to use the Teams meeting audio source instead of virtual_mic
        required_sources = ["teams_audio", "mic_sink.monitor", "speakers_sink.monitor"]
        available_sources = []
        
        for source in required_sources:
            if source in sources:
                available_sources.append(source)
                logger.info(f"✅ PulseAudio source '{source}' is available")
                logger.warning(f"⚠️ PulseAudio source '{source}' not found")
        
        # Prefer teams_audio for recording actual meeting participant speech
        if "teams_audio" in available_sources:
            return True, "teams_audio"
        elif "speakers_sink.monitor" in available_sources:
            logger.info("🔄 Using speakers_sink.monitor as fallback (captures all system audio)")
            return True, "speakers_sink.monitor"
        elif "mic_sink.monitor" in available_sources:
            return True, "mic_sink.monitor"
            return False, None
        
    except Exception as e:
        logger.warning(f"⚠️ PulseAudio check failed: {e}")
        error_logger.error(f"PulseAudio check failed: {e}")
        return False, None

# --- Helper Functions ---
def _click_if_present(selectors, timeout=8):
    for sel in selectors:
        try:
            el = WebDriverWait(driver, timeout).until(EC.element_to_be_clickable((By.CSS_SELECTOR, sel)))
            driver.execute_script("arguments[0].click();", el)
            return True
        except Exception:
            continue
    return False

def log_chat_message(message: str):
    """Log chat message for debugging (no actual sending if chat disabled)"""
    if ENABLE_CHAT:
        try:
            # This would be the actual chat sending logic
            chat_box = driver.find_element(By.TAG_NAME, "textarea")
            chat_box.send_keys(message)
            chat_box.send_keys(Keys.RETURN)
            logger.info(f"💬 Sent message: {message}")
        except Exception as e:
            logger.error(f"Failed to send chat message: {e}")
            error_logger.error(f"Chat message failed: {e}")
        logger.info(f"💬 Chat disabled - would send: {message}")

def parse_wait_command(message: str) -> int:
    """
    Parse wait command from chat message.
    Returns wait time in minutes, or 0 if not a valid wait command.
    """
    import re
    
    # Convert to lowercase for case-insensitive matching
    msg = message.lower().strip()
    
    # Look for patterns like "wait for 5 mins", "wait 2 min", "wait for 1 minute" 
    patterns = [
        r'wait\s+(?:for\s+)?(\d+)\s*(?:min|mins|minute|minutes)',
        r'wait\s+(\d+)',
        r'hold\s+(?:for\s+)?(\d+)\s*(?:min|mins|minute|minutes)',
        r'pause\s+(?:for\s+)?(\d+)\s*(?:min|mins|minute|minutes)'
    ]
    
    for pattern in patterns:
        match = re.search(pattern, msg)
        if match:
            try:
                wait_minutes = int(match.group(1))
                max_wait = BOT_CONFIG.get("max_wait_time_minutes", 3)
                
                if wait_minutes > max_wait:
                    logger.warning(f"⚠️ Requested wait time {wait_minutes}min exceeds max {max_wait}min")
                    return max_wait
                elif wait_minutes <= 0:
                    return 0
                else:
                    return wait_minutes
            except ValueError:
                continue
    
    return 0

def test_wait_command_parsing():
    """Test function for wait command parsing (for debugging)"""
    test_messages = [
        "wait for 5 mins",
        "wait 2 min", 
        "Wait for 1 minute",
        "can you wait for 3 minutes please",
        "hold for 2 mins",
        "pause 1 min",
        "wait for 10 minutes",  # Should be capped to max
        "just wait 0 mins",  # Should return 0
        "hello there"  # Should return 0
    ]
    
    logger.info("🧪 Testing wait command parsing...")
    for msg in test_messages:
        result = parse_wait_command(msg)
        logger.info(f"  '{msg}' -> {result} minutes")

def test_wait_system_integration():
    """Test the full wait system including TTS and timing."""
    logger.info("🧪 Testing wait system integration...")
    
    # Test with a 10-second wait (for quick testing)
    test_wait_time = 0.2  # 0.2 minutes = 12 seconds
    
    try:
        logger.info(f"Testing wait request handling for {test_wait_time} minutes...")
        handle_wait_request(test_wait_time)
        logger.info("✅ Wait system integration test passed")
        return True
    except Exception as e:
        logger.error(f"❌ Wait system integration test failed: {e}")
        return False

def check_for_wait_commands() -> int:
    """
    Check web app logs for chat messages containing wait commands.
    Returns wait time in minutes if found, 0 otherwise.
    Includes robust duplicate detection to handle web app sending same message 3-4 times.
    """
    try:
        log_element = driver.find_element(By.ID, "log")
        log_content = log_element.text
        
        # Look for recent chat messages in the log (last 15 lines for better coverage)
        recent_lines = log_content.split('\n')[-15:]
        
        # Enhanced duplicate tracking with multiple levels
        if not hasattr(check_for_wait_commands, 'processed_lines'):
            check_for_wait_commands.processed_lines = set()  # Track exact log lines
        if not hasattr(check_for_wait_commands, 'processed_wait_commands'):
            check_for_wait_commands.processed_wait_commands = set()  # Track wait command content
        if not hasattr(check_for_wait_commands, 'processed_message_content'):
            check_for_wait_commands.processed_message_content = set()  # Track message content
        
        for line in recent_lines:
            # Look for received message pattern from web app
            if "Received message from" in line:
                
                # Skip if we've already processed this exact log line
                if line in check_for_wait_commands.processed_lines:
                    logger.debug(f"🔄 Skipping duplicate log line: {line[:50]}...")
                    continue
                
                # Extract message content after the sender name
                # Format: "Received message from Name: message content"
                try:
                    # Find the actual message content after sender name
                    message_start = line.find("Received message from")
                    if message_start >= 0:
                        colon_pos = line.find(": ", message_start + len("Received message from"))
                        if colon_pos >= 0:
                            message_content = line[colon_pos + 2:].strip()
                            sender_part = line[message_start:colon_pos]
                            
                            # Skip if we've already processed this exact message content
                            if message_content in check_for_wait_commands.processed_message_content:
                                logger.debug(f"🔄 Skipping duplicate message content: '{message_content}'")
                                check_for_wait_commands.processed_lines.add(line)  # Still mark line as processed
                                continue
                            
                            # Check if this is a wait command
                            wait_time = parse_wait_command(message_content)
                            if wait_time > 0:
                                # Create a unique identifier for this wait command (sender + message + time)
                                wait_command_id = f"{sender_part}:{message_content}:{wait_time}"
                                
                                # Skip if we've already processed this exact wait command
                                if wait_command_id in check_for_wait_commands.processed_wait_commands:
                                    logger.info(f"🔄 Skipping duplicate wait command: '{message_content}' -> {wait_time} minutes")
                                    check_for_wait_commands.processed_lines.add(line)
                                    check_for_wait_commands.processed_message_content.add(message_content)
                                    continue
                                
                                # This is a new, valid wait command - process it
                                logger.info(f"✅ Found NEW wait command from {sender_part.replace('Received message from ', '')}: '{message_content}' -> {wait_time} minutes")
                                
                                # Mark everything as processed to prevent duplicates
                                check_for_wait_commands.processed_lines.add(line)
                                check_for_wait_commands.processed_message_content.add(message_content)
                                check_for_wait_commands.processed_wait_commands.add(wait_command_id)
                                
                                return wait_time
                            else:
                                # Not a wait command, but still track to avoid reprocessing
                                check_for_wait_commands.processed_lines.add(line)
                                check_for_wait_commands.processed_message_content.add(message_content)
                                
                except Exception as parse_error:
                    logger.debug(f"⚠️ Error parsing message line: {parse_error}")
                    continue
        
        # Cleanup mechanism: keep tracking sets manageable (max 50 items each)
        if hasattr(check_for_wait_commands, 'processed_lines') and len(check_for_wait_commands.processed_lines) > 50:
            # Keep only the most recent 25 items
            recent_lines = list(check_for_wait_commands.processed_lines)[-25:]
            check_for_wait_commands.processed_lines = set(recent_lines)
            logger.debug("🧹 Cleaned up processed_lines cache")
            
        if hasattr(check_for_wait_commands, 'processed_message_content') and len(check_for_wait_commands.processed_message_content) > 50:
            recent_messages = list(check_for_wait_commands.processed_message_content)[-25:]
            check_for_wait_commands.processed_message_content = set(recent_messages)
            logger.debug("🧹 Cleaned up processed_message_content cache")
            
        if hasattr(check_for_wait_commands, 'processed_wait_commands') and len(check_for_wait_commands.processed_wait_commands) > 50:
            recent_commands = list(check_for_wait_commands.processed_wait_commands)[-25:]
            check_for_wait_commands.processed_wait_commands = set(recent_commands)
            logger.debug("🧹 Cleaned up processed_wait_commands cache")
        
        return 0
        
    except Exception as e:
        logger.debug(f"⚠️ Error checking for wait commands: {e}")
        return 0

def handle_wait_request(wait_minutes: int):
    """
    Handle wait request by responding and waiting.
    """
    try:
        # Respond to the wait request
        response_text = f"Sure, I will wait for {wait_minutes} minute{'s' if wait_minutes != 1 else ''}."
        response_wav = generate_tts_wav(response_text)
        play_into_mic(response_wav)
        
        # Log the wait period
        logger.info(f"⏰ Starting wait period: {wait_minutes} minutes")
        log_chat_message(f"Waiting for {wait_minutes} minute{'s' if wait_minutes != 1 else ''}...")
        
        # Wait the specified time
        wait_seconds = wait_minutes * 60
        time.sleep(wait_seconds)
        
        # Notify that waiting is over
        logger.info(f"✅ Wait period completed: {wait_minutes} minutes")
        ready_text = "Thank you for waiting. Let's continue with the interview."
        ready_wav = generate_tts_wav(ready_text)
        play_into_mic(ready_wav)
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Error during wait period: {e}")
        return False

def join_meeting_via_web_app():
    """Open Vite web application, fill credentials, and join meeting"""
    # Build URL with query params to prefill values for the web app
    url = WEB_APP_URL
    params = []
    if ACS_CONNECTION_STRING:
        params.append(("acsConnectionString", ACS_CONNECTION_STRING))
    if MEETING_URL:
        params.append(("meetingLink", MEETING_URL))
    # enable autoJoin default true if web_Config has autoJoin true
    auto_join = WEB_CFG.get("autoJoin", True)
    if auto_join:
        params.append(("autoJoin", "true"))
    if params:
        from urllib.parse import urlencode
        url = WEB_APP_URL + ("?" + urlencode(params))

    logger.info(f"🌐 Opening web application: {url}")
    driver.get(url)

    try:
        # Wait for page to load (connection string field present)
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "#acsConnectionString"))
        )
        logger.info("✅ Web application loaded successfully")

        # Fill ACS connection string
        if ACS_CONNECTION_STRING:
            try:
                conn_input = driver.find_element(By.ID, "acsConnectionString")
                conn_input.clear()
                conn_input.send_keys(ACS_CONNECTION_STRING)
                logger.info("🔗 ACS connection string filled in web app")
            except Exception as e:
                logger.warning(f"Failed to fill ACS connection string: {e}")

        # Fill Meeting Link
        if MEETING_URL:
            try:
                meeting_input = driver.find_element(By.ID, "meetingLink")
                meeting_input.clear()
                meeting_input.send_keys(MEETING_URL)
                logger.info("� Meeting link filled in web app")
            except Exception as e:
                logger.warning(f"Failed to fill meeting link: {e}")

        # Wait a moment for any auto-join logic to execute
        time.sleep(3)

        # If autoJoin is enabled, don't click join to avoid duplicate joins
        if auto_join:
            logger.info("🤖 Auto-join enabled; skipping manual join click")
            # Click join manually when auto-join isn't requested
            try:
                join_button = driver.find_element(By.ID, "joinBtn")
                if join_button.is_enabled():
                    logger.info("🚀 Clicking join button...")
                    driver.execute_script("arguments[0].click();", join_button)
                    logger.info("✅ Join button clicked")
                    logger.info("ℹ️ Join button is disabled, waiting...")
            except Exception as e:
                logger.warning(f"Could not click join button: {e}")

        # Initial small wait and verify web app is ready
        logger.info("⏳ Waiting for meeting join to start...")
        time.sleep(3)
        
        # Verify the web app log element exists and has some content
        try:
            log_element = driver.find_element(By.ID, "log")
            initial_log = log_element.text
            logger.info(f"✅ Web app log element found, initial content: {len(initial_log)} chars")
            if len(initial_log) > 0:
                logger.debug(f"📝 Initial log sample: {initial_log[-200:] if len(initial_log) > 200 else initial_log}")
            else:
                logger.warning("⚠️ Web app log is empty - may need more time to initialize")
                time.sleep(5)  # Give extra time if log is empty
        except Exception as e:
            logger.error(f"❌ Cannot find web app log element: {e}")
            logger.error("❌ This will cause connection detection to fail")
            time.sleep(5)  # Still try to proceed

        # Poll the web app log for lobby/connected state
        start = time.time()
        connected_logged = False
        lobby_count = 0
        last_state_detected = None
        
        while time.time() - start < 180:  # up to 3 minutes to be admitted
            try:
                log_element = driver.find_element(By.ID, "log")
                log_content = log_element.text
                tail = log_content[-800:]  # Increased from 600 to capture more
                
                # Debug: Show the tail content every 10 seconds for troubleshooting
                if int(time.time() - start) % 10 == 0 and int(time.time() - start) > 0:
                    logger.debug(f"🔍 Log tail (last 200 chars): ...{tail[-200:]}")
                
                if "Call state: Connected" in tail:
                    connected_logged = True
                    logger.info("✅ Call connected (from web app log)")
                    break
                elif "Call state: InLobby" in tail or "Waiting in lobby" in tail:
                    lobby_count += 1
                    if lobby_count == 1:
                        logger.info("🔒 In lobby, waiting to be admitted...")
                        last_state_detected = "InLobby"
                    elif lobby_count % 15 == 0:  # Log every 30 seconds (15 * 2sec intervals)
                        logger.info(f"🔒 Still in lobby after {int(time.time() - start)}s...")
                elif "Call state:" in tail:
                    # Capture any other call states
                    import re
                    state_match = re.search(r"Call state: (\w+)", tail)
                    if state_match and state_match.group(1) != last_state_detected:
                        new_state = state_match.group(1)
                        logger.info(f"📞 Call state changed to: {new_state}")
                        last_state_detected = new_state
                        if new_state == "Connected":
                            connected_logged = True
                            logger.info("✅ Call connected (detected state change)")
                            break
                            
            except Exception as e:
                logger.debug(f"⚠️ Error reading web app log: {e}")
                pass
            time.sleep(2)

        if not connected_logged:
            # Try one final check with full log content
            try:
                log_element = driver.find_element(By.ID, "log")
                full_log = log_element.text
                logger.warning(f"⚠️ Final log check - last 300 chars: ...{full_log[-300:]}")
                
                # Look for any connection indicators in the full log
                connection_indicators = ["Connected", "unmuted", "microphone", "joined"]
                found_indicators = [ind for ind in connection_indicators if ind.lower() in full_log.lower()]
                
                if found_indicators:
                    logger.info(f"✅ Found connection indicators: {found_indicators}")
                    logger.info("✅ Assuming connection is established based on indicators")
                    connected_logged = True
                else:
                    logger.warning("⚠️ No connection indicators found in logs")
                    
            except Exception as e:
                logger.warning(f"⚠️ Final log check failed: {e}")
            
            if not connected_logged:
                logger.warning("⚠️ Did not observe 'Connected' state within timeout")
                logger.warning("⚠️ Proceeding cautiously - interview will start in 10 seconds")
                logger.warning("⚠️ If you manually admitted the bot, this is expected behavior")
                time.sleep(5)  # Give a bit more time
            else:
                logger.info("✅ Connection confirmed via indicators")
            
            # Give the web SDK a moment to auto-unmute if allowed
            time.sleep(2)
        
        logger.info("✅ Web application join flow complete")
            
    except Exception as e:
        logger.error(f"Failed to join via web app: {e}")
        error_logger.error(f"Web app join failed: {e}")

def join_meeting():
    """Wrapper function to maintain compatibility"""
    join_meeting_via_web_app()

def generate_tts_wav(text: str) -> Path:
    """Generate TTS audio with Azure Speech Services only"""
    try:
        logger.info("🔊 Using Azure Speech Services TTS...")
        azure_wav = azure_speech.speak_text(text)
        if azure_wav and azure_wav.exists():
            logger.info("✅ Azure Speech TTS successful")
            return azure_wav
        raise RuntimeError("Azure TTS failed to produce audio")
    except Exception as e:
        logger.error(f"TTS generation failed: {e}")
        error_logger.error(f"TTS generation failed: {e}")
        # Minimal fallback: short tone using numpy + ffmpeg
        tmpdir = Path(tempfile.mkdtemp(prefix="tts_", dir="/tmp"))
        wav = tmpdir / "tts.wav"
        raw = tmpdir / "beep.f32"
        sr = AUDIO_SETTINGS.get("sample_rate", 16000)
        t = np.linspace(0, 0.4, int(sr*0.4), False)
        tone = (0.15*np.sin(2*np.pi*660*t)).astype(np.float32)
        raw.write_bytes(tone.tobytes())
        subprocess.run(["ffmpeg", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", str(raw), str(wav)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return wav

def play_into_mic(wav_path: Path):
    """Play TTS into Teams input (mic_sink/virtual_mic) and optionally mirror to speakers without feedback."""
    try:
        logger.info(f"🎤 Playing audio to Teams mic via mic_sink: {wav_path}")
        
        file_size = wav_path.stat().st_size
        if file_size < 1000:
            logger.warning("⚠️ Audio file seems too small, may be corrupted")
        
        # Save copy for debugging/host
        import shutil, time
        shared_audio_dir = Path("/app/audio_output"); shared_audio_dir.mkdir(exist_ok=True)
        timestamp = int(time.time() * 1000)
        host_audio_file = shared_audio_dir / f"bot_audio_{timestamp}_{wav_path.name}"
        try:
            shutil.copy2(wav_path, host_audio_file)
        except Exception:
            pass

        # Ensure sinks exist
        subprocess.run(["pactl", "load-module", "module-null-sink", "sink_name=mic_sink"], capture_output=True)
        subprocess.run(["pactl", "load-module", "module-null-sink", "sink_name=speakers_sink"], capture_output=True)

        # Play to mic sink so Chrome's input (virtual_mic -> mic_sink.monitor) gets the TTS
        res_mic = subprocess.run(["paplay", "--device=mic_sink", str(wav_path)], capture_output=True, text=True, timeout=30)
        if res_mic.returncode != 0:
            logger.warning(f"⚠️ paplay to mic_sink failed: {res_mic.stderr}")
            logger.info("✅ TTS sent to Teams input")

        # Optional: mirror to speakers for local monitoring without affecting Teams input
        if BOT_SETTINGS.get("monitor_tts_locally", False):
            res_spk = subprocess.run(["paplay", "--device=speakers_sink", str(wav_path)], capture_output=True, text=True, timeout=30)
            if res_spk.returncode != 0:
                logger.warning(f"⚠️ paplay to speakers_sink failed: {res_spk.stderr}")
                logger.info("👂 Local monitor playback done")

    except subprocess.TimeoutExpired:
        logger.error("❌ Audio playback timed out")
        error_logger.error("Audio playback timeout")
    except Exception as e:
        logger.error(f"Failed to play audio: {e}")
        error_logger.error(f"Audio playback failed: {e}")


def play_into_mic(wav_path: Path):
    """Play audio ONLY to Teams microphone input - no echo to user"""
    try:
        logger.info(f"🎤 Playing audio to Teams mic: {wav_path}")
        file_size = wav_path.stat().st_size
        if file_size < 1000:
            logger.warning("⚠️ Audio file seems too small, may be corrupted")
        # Save a copy for debugging
        import shutil, time as _t
        shared_audio_dir = Path("/app/audio_output"); shared_audio_dir.mkdir(exist_ok=True)
        timestamp = int(_t.time() * 1000)
        try:
            shutil.copy2(wav_path, shared_audio_dir / f"bot_audio_{timestamp}_{wav_path.name}")
        except Exception:
            pass
        # Ensure sinks and play to mic_sink
        subprocess.run(["pactl", "load-module", "module-null-sink", "sink_name=mic_sink"], capture_output=True)
        res_mic = subprocess.run(["paplay", "--device=mic_sink", str(wav_path)], capture_output=True, text=True, timeout=30)
        if res_mic.returncode != 0:
            logger.warning(f"⚠️ paplay to mic_sink failed: {res_mic.stderr}")
            logger.info("✅ TTS sent to Teams input")
    except subprocess.TimeoutExpired:
        logger.error("❌ Audio playback timed out")
        error_logger.error("Audio playback timeout")
    except Exception as e:
        logger.error(f"Failed to play audio: {e}")
        error_logger.error(f"Audio playback failed: {e}")

def record_audio(duration: int = 10, source: str = "teams_audio") -> Path:
    """Record audio with improved error handling and validation"""
    tmpdir = Path(tempfile.mkdtemp(prefix="audio_record_", dir="/tmp"))
    output_file = tmpdir / "recording.wav"
    
    max_retries = 2
    
    for attempt in range(max_retries):
        try:
            logger.info(f"🎤 Recording audio from '{source}' for {duration}s (attempt {attempt + 1})")
            
            # Enhanced recording with audio preprocessing for better speech recognition
            cmd = [
                "ffmpeg", "-hide_banner", "-loglevel", "warning",
                "-f", "pulse", "-i", source,
                "-t", str(duration),
                "-ac", str(AUDIO_SETTINGS.get("channels", 1)),
                "-ar", str(AUDIO_SETTINGS.get("sample_rate", 16000)),
                # Audio preprocessing tuned for speech; reduce music/echo
                "-filter:a", "highpass=f=120,lowpass=f=3500,acompressor=threshold=-21dB:ratio=3:attack=20:release=250:makeup=3,dynaudnorm=f=100:g=15:p=0.9",
                "-acodec", "pcm_s16le",  # Ensure PCM 16-bit format for Azure Speech
                "-y", str(output_file)
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=duration + 10)
            
            if result.returncode != 0:
                logger.warning(f"⚠️ ffmpeg recording failed (attempt {attempt + 1}): {result.stderr}")
                
                if "Invalid data" in result.stderr:
                    logger.warning("❌ Invalid data detected in recording")
                    error_logger.error(f"Invalid audio data (attempt {attempt + 1}): {result.stderr}")
                    
                    if attempt < max_retries - 1:
                        logger.info("🔄 Retrying recording with new temp file...")
                        time.sleep(1)
                        continue
                    error_logger.error(f"ffmpeg recording error: {result.stderr}")
            
            # Check if file was created and has reasonable size
            if output_file.exists():
                file_size = output_file.stat().st_size
                min_size = AUDIO_SETTINGS.get("min_audio_size_kb", 5) * 1024
                
                logger.info(f"📊 Recorded audio file size: {file_size} bytes")
                
                if file_size >= min_size:
                    logger.info("✅ Audio recording successful")
                    return output_file
                    logger.warning(f"⚠️ Recorded file too small ({file_size} bytes), expected at least {min_size} bytes")
                    
                    if attempt < max_retries - 1:
                        logger.info("🔄 Retrying recording...")
                        time.sleep(1)
                        continue
                logger.warning("⚠️ Audio file was not created")
                
        except subprocess.TimeoutExpired:
            logger.error(f"❌ Recording timed out after {duration + 10}s")
            error_logger.error(f"Recording timeout (attempt {attempt + 1})")
            
        except Exception as e:
            logger.error(f"❌ Recording failed (attempt {attempt + 1}): {e}")
            error_logger.error(f"Recording failed: {e}")
    
    # If all attempts failed, return None
    logger.error("❌ All recording attempts failed")
    return None

def transcribe_audio(audio_file: Path) -> str:
    """Transcribe audio with Azure Speech Services"""
    try:
        if not audio_file or not audio_file.exists():
            logger.warning("⚠️ No audio file to transcribe")
            return ""
        
        file_size = audio_file.stat().st_size
        logger.info(f"📊 Transcribing audio file: {file_size} bytes")
        
        # Check minimum file size
        min_size = AUDIO_SETTINGS.get("min_audio_size_kb", 5) * 1024
        if file_size < min_size:
            logger.warning(f"⚠️ Audio file too small for transcription ({file_size} bytes)")
            return ""
        
        # Debug: Save audio file to shared volume for analysis
        try:
            import shutil
            shared_audio_dir = Path("/app/audio_output")
            shared_audio_dir.mkdir(exist_ok=True)
            
            timestamp = int(time.time() * 1000)
            debug_audio_file = shared_audio_dir / f"recorded_audio_{timestamp}.wav"
            shutil.copy2(audio_file, debug_audio_file)
            logger.info(f"🔍 Audio file saved for debugging: {debug_audio_file}")
        except Exception as e:
            logger.warning(f"⚠️ Could not save debug audio file: {e}")
        
        # Use Azure Speech Services for transcription
        text = azure_speech.transcribe_audio(audio_file)
        
        if text and text.strip():
            word_count = len(text.split())
            logger.info(f"📝 Azure Speech transcribed {word_count} words: {text[:100]}...")
            return text
        else:
            logger.warning("⚠️ Empty transcription result from Azure Speech")
            
            # Enhanced fallback: Try alternative Azure Speech settings
            logger.info("🔄 Trying alternative Azure Speech configuration...")
            try:
                # Create a copy of the audio file with different preprocessing
                import shutil
                alt_audio_dir = Path(tempfile.mkdtemp(prefix="alt_audio_", dir="/tmp"))
                alt_audio_file = alt_audio_dir / "processed.wav"
                
                # Try with different audio preprocessing - no filters this time
                subprocess.run([
                    "ffmpeg", "-hide_banner", "-loglevel", "warning",
                    "-i", str(audio_file),
                    "-ac", "1", "-ar", "16000",
                    "-acodec", "pcm_s16le",
                    "-y", str(alt_audio_file)
                ], check=True, capture_output=True, timeout=30)
                
                if alt_audio_file.exists():
                    logger.info(f"🔄 Trying transcription with alternative audio processing...")
                    alt_text = azure_speech.transcribe_audio(alt_audio_file)
                    
                    if alt_text:
                        logger.info(f"✅ Alternative processing successful: {alt_text[:100]}...")
                        return alt_text
                        logger.warning("⚠️ Alternative processing also failed")
                
            except Exception as e:
                logger.warning(f"⚠️ Alternative processing failed: {e}")
            
            # Debug: Try to analyze the audio file with ffprobe
            try:
                result = subprocess.run([
                    "ffprobe", "-v", "quiet", "-print_format", "json", 
                    "-show_format", "-show_streams", str(audio_file)
                ], capture_output=True, text=True, timeout=10)
                
                if result.returncode == 0:
                    import json
                    audio_info = json.loads(result.stdout)
                    logger.info(f"🔍 Audio analysis: {audio_info}")
                    logger.warning(f"⚠️ Audio analysis failed: {result.stderr}")
            except Exception as e:
                logger.warning(f"⚠️ Could not analyze audio file: {e}")
            
            return ""
            
    except Exception as e:
        logger.error(f"❌ Transcription failed: {e}")
        error_logger.error(f"Transcription error: {e}")
        return ""

def record_audio_with_wait_monitoring(duration: int = 10, source: str = "teams_audio", question: dict = None) -> Path:
    """
    Record audio with wait command monitoring during the recording period.
    
    Args:
        duration: Recording duration in seconds
        source: PulseAudio source for recording
        question: Question object (for re-asking after wait)
        
    Returns:
        Path to recorded audio file, or None if recording failed
    """
    # Check for wait commands before starting recording
    wait_minutes = check_for_wait_commands()
    if wait_minutes > 0:
        handle_wait_request(wait_minutes)
        # After wait, re-ask the question and try recording again
        if question:
            question_text = question.get("description", "")
            question_prompt = f"Now, let's continue with the question: {question_text}. Please take your time to answer."
            question_wav = generate_tts_wav(question_prompt)
            play_into_mic(question_wav)
            time.sleep(3)  # Brief pause
    
    # Proceed with normal recording
    return record_audio(duration=duration, source=source)

def ask_question_and_get_answer(question: dict, timeout_seconds: int = 60, audio_source: str = "teams_audio") -> str:
    """
    Ask a question via TTS, capture candidate's spoken response, and return transcript.
    
    Args:
        question: Question object with description
        timeout_seconds: Max time to wait for answer (configurable via config.json bot.answer_timeout, default 60s)
        audio_source: PulseAudio source for recording
        
    Returns:
        Candidate's transcribed response
    """
    question_text = question.get("description", "")
    logger.info(f"❓ Asking question: {question_text}")
    
    # Generate and play question
    question_prompt = f"Here is your question: {question_text}. Please take your time to answer."
    
    try:
        question_wav = generate_tts_wav(question_prompt)
        play_into_mic(question_wav)
        
        # Log chat message (but don't send if disabled)
        log_chat_message(f"Question: {question_text}")
        
        # Brief pause before starting to listen
        time.sleep(3)
        
        # Record candidate's response with intelligent source selection
        logger.info(f"🎧 Listening for answer (timeout: {timeout_seconds}s)...")
        
        # Check if teams_audio is active, if not use fallback
        try:
            result = subprocess.run(["pactl", "list", "sources"], capture_output=True, text=True, timeout=5)
            if "teams_audio" in result.stdout and "RUNNING" in result.stdout:
                selected_source = audio_source
                logger.info(f"✅ Using primary audio source: {selected_source}")
                # Fallback to speakers_sink.monitor which carries remote participants' audio
                selected_source = "speakers_sink.monitor"
                logger.info(f"🔄 teams_audio idle, fallback to: {selected_source}")
        except Exception as e:
            logger.warning(f"⚠️ Could not check audio source status: {e}")
            selected_source = audio_source
        
        # Record audio with wait command monitoring
        audio_file = record_audio_with_wait_monitoring(duration=timeout_seconds, source=selected_source, question=question)
        
        if audio_file:
            # Acknowledge receipt immediately after recording completes
            ack_text = "Thank you for your answer. Let me process that."
            ack_wav = generate_tts_wav(ack_text)
            play_into_mic(ack_wav)
            
            # Transcribe the response
            candidate_answer = transcribe_audio(audio_file)
            
            # Ensure we never get None - convert to empty string if needed
            if candidate_answer is None:
                candidate_answer = ""
                logger.warning("⚠️ transcribe_audio returned None, converted to empty string")
            
            if candidate_answer and candidate_answer.strip():
                # Check if answer meets minimum word threshold
                word_count = len(candidate_answer.split())
                min_words = BOT_CONFIG.get("min_response_words", 5)
                
                if word_count >= min_words:
                    logger.info(f"✅ Captured answer ({word_count} words): {candidate_answer[:100]}...")
                    return candidate_answer
                else:
                    logger.warning(f"⚠️ Answer too short ({word_count} words, need {min_words}): {candidate_answer}")
                    # Will trigger retry below
            else:
                logger.warning("⚠️ No valid transcription from candidate")
        else:
            logger.warning("⚠️ No audio captured from candidate")
        
        # Handle no response case or short answer - ask for retry once
        if 'candidate_answer' in locals() and candidate_answer.strip():
            retry_text = f"Your answer seems too brief. Can you please provide a more detailed answer for the question: {question_text}"
        else:
            retry_text = f"I didn't receive a clear answer. Can you please answer again for the question: {question_text}"
        retry_wav = generate_tts_wav(retry_text)
        play_into_mic(retry_wav)
        
        # Brief pause before retry recording
        time.sleep(3)
        
        # Try recording one more time with wait command monitoring
        logger.info(f"🔄 Retry recording for question (timeout: {timeout_seconds}s)...")
        retry_audio_file = record_audio_with_wait_monitoring(duration=timeout_seconds, source=selected_source, question=question)
        
        if retry_audio_file:
            # Acknowledge receipt for retry
            ack_text = "Thank you for your answer. Let me process that."
            ack_wav = generate_tts_wav(ack_text)
            play_into_mic(ack_wav)
            
            # Transcribe the retry response
            retry_candidate_answer = transcribe_audio(retry_audio_file)
            
            # Ensure we never get None - convert to empty string if needed
            if retry_candidate_answer is None:
                retry_candidate_answer = ""
                logger.warning("⚠️ transcribe_audio returned None on retry, converted to empty string")
            
            if retry_candidate_answer and retry_candidate_answer.strip():
                # Check word count for retry answer
                retry_word_count = len(retry_candidate_answer.split())
                min_words = BOT_CONFIG.get("min_response_words", 5)
                
                if retry_word_count >= min_words:
                    logger.info(f"✅ Retry successful ({retry_word_count} words): {retry_candidate_answer[:100]}...")
                    return retry_candidate_answer
                else:
                    logger.warning(f"⚠️ Retry answer also too short ({retry_word_count} words, need {min_words})")
                    logger.warning("⚠️ Will proceed with short answer as retry limit reached")
                    return retry_candidate_answer  # Return even if short, since we only retry once
            else:
                logger.warning("⚠️ Retry also failed to get clear answer")
        else:
            logger.warning("⚠️ Retry recording also failed")
        
        # Final fallback - move to next question
        final_text = "I still didn't receive a sufficient response. Let's move to the next question."
        final_wav = generate_tts_wav(final_text)
        play_into_mic(final_wav)
        
        return ""
            
    except Exception as e:
        logger.error(f"Error during question/answer: {e}")
        error_logger.error(f"Question/answer error: {e}")
        return ""

def conduct_automated_interview():
    """Conduct the complete automated interview process."""
    logger.info("🎯 Starting automated interview process...")
    
    try:
        # Step 1: Prepare interview session
        interview_data = interview_orchestrator.prepare_interview()
        logger.info("✅ Interview session prepared")
        
        # Step 2: Fetch questions
        questions = interview_orchestrator.fetch_questions()
        
        if not questions:
            logger.error("❌ No questions found for interview")
            return
        
        logger.info(f"📚 Retrieved {len(questions)} questions for interview")
        
        # Get the best audio source for recording (Teams meeting audio)
        _, audio_source = check_pulseaudio_sources()
        if not audio_source:
            logger.warning("⚠️ No suitable audio source found, using teams_audio fallback")
            audio_source = "teams_audio"
        
        # Announce start of technical interview
        intro_text = f"We will now begin the technical interview. I have {len(questions)} questions for you. Please answer each question thoroughly."
        intro_wav = generate_tts_wav(intro_text)
        play_into_mic(intro_wav)
        log_chat_message(f"Technical Interview Started - {len(questions)} questions")
        
        time.sleep(3)
        
        # Step 3: Process each question
        for i, question in enumerate(questions, 1):
            logger.info(f"🎯 Processing question {i}/{len(questions)}")
            
            # Check for wait commands before asking each question
            wait_minutes = check_for_wait_commands()
            if wait_minutes > 0:
                handle_wait_request(wait_minutes)
            
            # Ask question and get candidate response
            answer_timeout = BOT_CONFIG.get("answer_timeout", 60)  # Default to 60s if not configured
            candidate_answer = ask_question_and_get_answer(
                question, 
                timeout_seconds=answer_timeout,
                audio_source=audio_source
            )
            
            # Process the answer using the evaluator
            if candidate_answer.strip():
                feedback_response = interview_orchestrator.process_question_answer(question, candidate_answer)
                logger.info(f"✅ Question {i} feedback submitted")
            else:
                # Handle no response case
                feedback_response = interview_orchestrator.process_question_answer(question, "No response provided")
                logger.info(f"⚠️ Question {i} marked as no response")
            
            # Brief pause between questions
            if i < len(questions):
                time.sleep(2)
        
        # Step 4: Finalize interview
        logger.info("🏁 All questions completed, finalizing interview...")
        
        final_text = "Thank you for completing the technical interview. I will now process your responses and provide feedback."
        final_wav = generate_tts_wav(final_text)
        play_into_mic(final_wav)
        log_chat_message("Interview completed - Processing results...")
        
        # Complete the evaluation
        final_result = interview_orchestrator.finalize_interview_evaluation()
        
        # Announce results
        result_text = f"Interview completed. Recruiter will get back to you shortly. Thank you for your time."
        result_wav = generate_tts_wav(result_text)
        play_into_mic(result_wav)
        log_chat_message(f"Final Result: {final_result.get('result', 'Unknown')}")
        
        logger.info("🎉 Interview process completed successfully")
        
        # Log interview summary
        summary = interview_orchestrator.get_interview_summary()
        logger.info(f"📊 Interview Summary: {json.dumps(summary, indent=2)}")
        
    except Exception as e:
        logger.error(f"❌ Error during automated interview: {e}")
        error_logger.error(f"Automated interview error: {e}")
        
        # Try to inform candidate of technical issue
        try:
            error_text = "I'm experiencing technical difficulties. Please contact the interviewer directly."
            error_wav = generate_tts_wav(error_text)
            play_into_mic(error_wav)
            log_chat_message("Technical issue - Please contact interviewer")
        except:
            pass
    
    finally:
        # Cleanup interview session
        interview_orchestrator.cleanup()

def leave_meeting_and_cleanup():
    """Leave the Teams meeting and clean up resources."""
    logger.info("👋 Leaving meeting and cleaning up...")
    
    try:
        # Send goodbye message
        goodbye_text = "Thank you for the interview. I am now leaving the meeting. Have a great day!"
        goodbye_wav = generate_tts_wav(goodbye_text)
        play_into_mic(goodbye_wav)
        log_chat_message("Interview bot leaving meeting - Thank you!")
        
        time.sleep(2)

        # Ask the web app to hang up before closing the browser
        try:
            logger.info("📞 Hanging up the call via web SDK...")
            driver.execute_script("return window.botLeaveCall && window.botLeaveCall();")
            # Wait briefly to let the hang up complete
            time.sleep(2)
        except Exception as e:
            logger.warning(f"⚠️ Could not invoke hang up via web app: {e}")
        
    except Exception as e:
        logger.error(f"Error during goodbye: {e}")
        error_logger.error(f"Goodbye error: {e}")
    
    finally:
        # Clean up browser and other resources
        if 'driver' in globals():
            try:
                driver.quit()
            except:
                pass
        
        # Clean up Chrome profile directory
        try:
            if 'chrome_profile_dir' in globals() and chrome_profile_dir.exists():
                import shutil
                shutil.rmtree(chrome_profile_dir, ignore_errors=True)
                logger.info(f"🧹 Cleaned up Chrome profile directory: {chrome_profile_dir.name}")
        except Exception as e:
            logger.warning(f"⚠️ Failed to clean up Chrome profile: {e}")
        
        logger.info("✅ Cleanup completed")

def run_health_checks():
    """Run startup health checks"""
    logger.info("🏥 Running health checks...")
    
    # Check Speech Services (Azure + ElevenLabs fallback)
    speech_services_ok = check_speech_services()
    
    # Check PulseAudio
    pulseaudio_ok, audio_source = check_pulseaudio_sources()
    
    # Create logs directory
    Path("logs").mkdir(exist_ok=True)
    
    logger.info(f"🏥 Health check results:")
    logger.info(f"   Speech Services: {'✅' if speech_services_ok else '⚠️'}")
    logger.info(f"   PulseAudio: {'✅' if pulseaudio_ok else '⚠️'}")
    logger.info(f"   Chat enabled: {'✅' if ENABLE_CHAT else '❌'}")
    
    if not pulseaudio_ok:
        logger.warning("⚠️ PulseAudio issues detected - audio recording may fail")
    
    return speech_services_ok, pulseaudio_ok

# --- Main ---
if __name__ == "__main__":
    import sys
    
    # Check for test mode
    if args.test_mode == "test-wait":
        logger.info("🧪 Running wait command tests...")
        
        # Test parsing only
        test_wait_command_parsing()
        
        # Test integration (requires audio setup)
        try:
            logger.info("🔧 Setting up audio for integration test...")
            speech_ok, audio_ok = run_health_checks()
            
            if speech_ok and audio_ok:
                test_wait_system_integration()
                logger.info("✅ All wait command tests completed successfully")
            else:
                logger.warning("⚠️ Skipping integration test - audio/speech services not ready")
        except Exception as e:
            logger.error(f"❌ Wait system integration test failed: {e}")
        
        sys.exit(0)
    
    try:
        logger.info(f"🚀 {BOT_NAME} starting up...")
        
        # Run health checks
        speech_services_ok, pulseaudio_ok = run_health_checks()
        
        # Join meeting
        join_meeting()
        
        # Wait for meeting to fully load and microphone to be ready
        logger.info("⏳ Waiting for meeting to load completely...")
        time.sleep(5)
        
        # Greet the room via virtual mic and optionally chat
        try:
            logger.info(f"📢 Generating greeting: '{GREETING_TEXT}'")
            greet_wav = generate_tts_wav(GREETING_TEXT)
            
            logger.info("🎤 Playing greeting through microphone...")
            play_into_mic(greet_wav)
            
            # Wait a bit then optionally send chat message
            time.sleep(3)
            logger.info("💬 Sending greeting via chat...")
            log_chat_message(GREETING_TEXT)
            
            logger.info("✅ Greeting completed!")
        except Exception as e:
            logger.error(f"Greeting failed: {e}")
            error_logger.error(f"Greeting error: {e}")
            logger.info("⚠️ Continuing without greeting...")
        
        # Start automated interview process
        conduct_automated_interview()
        
        # Leave meeting after interview completion
        leave_meeting_and_cleanup()
        
    except Exception as e:
        logger.error(f"❌ Critical error: {e}")
        error_logger.error(f"Critical error: {e}")
    finally:
        logger.info("👋 Exiting bot...")
        if 'driver' in globals():
            try:
                driver.quit()
            except:
                pass
        
        # Clean up Chrome profile directory
        try:
            if 'chrome_profile_dir' in globals() and chrome_profile_dir.exists():
                import shutil
                shutil.rmtree(chrome_profile_dir, ignore_errors=True)
                logger.info(f"🧹 Cleaned up Chrome profile directory: {chrome_profile_dir.name}")
        except Exception as e:
            logger.warning(f"⚠️ Failed to clean up Chrome profile: {e}")
