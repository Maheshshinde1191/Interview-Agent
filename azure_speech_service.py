"""
Azure Speech Services wrapper for both Speech-to-Text and Text-to-Speech
Replaces OpenAI Whisper and ElevenLabs functionality
"""

import os
import json
import logging
import tempfile
import subprocess
from pathlib import Path
from typing import Optional, Union
import azure.cognitiveservices.speech as speechsdk
import io

# Setup logging
logger = logging.getLogger("AzureSpeechService")

class AzureSpeechService:
    """Unified Azure Speech Services for STT and TTS"""
    
    def __init__(self, config: dict):
        """Initialize Azure Speech Services with config"""
        self.config = config
        self.speech_config = config.get("speech", {})
        
        # Get Azure Speech credentials
        self.subscription_key = self.speech_config.get("subscription_key")
        self.service_region = self.speech_config.get("service_region")
        self.tts_voice = self.speech_config.get("tts_voice", "en-US-JennyNeural")
        self.stt_language = self.speech_config.get("stt_language", "en-US")
        self.audio_format = self.speech_config.get("audio_format", "riff-16khz-16bit-mono-pcm")
        
        # Audio settings from config
        self.audio_settings = config.get("audio_settings", {})
        self.sample_rate = self.audio_settings.get("sample_rate", 16000)
        self.channels = self.audio_settings.get("channels", 1)
        
        if not self.subscription_key or not self.service_region:
            raise ValueError("Azure Speech subscription_key and service_region are required in config.json")
        
        # Initialize Azure Speech Config
        self.speech_config_obj = speechsdk.SpeechConfig(
            subscription=self.subscription_key,
            region=self.service_region
        )
        
        logger.info(f"🔧 Azure Speech Services initialized (region: {self.service_region})")
        logger.info(f"🎤 STT Language: {self.stt_language}")
        logger.info(f"🔊 TTS Voice: {self.tts_voice}")

    def transcribe_audio(self, audio_input: Union[str, Path, bytes]) -> str:
        """
        Transcribe audio to text using Azure Speech Services.
        Accepts a file path/Path or raw bytes. Returns the recognized text, or "" on failure.
        """
        try:
            audio_file: Optional[Path] = None
            # Build audio config
            if isinstance(audio_input, (str, Path)):
                audio_file = Path(audio_input)
                if not audio_file.exists():
                    logger.warning(f"⚠️ Audio file not found: {audio_file}")
                    return ""
                if audio_file.stat().st_size < self.audio_settings.get("min_audio_size_kb", 5) * 1024:
                    logger.warning("⚠️ Audio file too small for transcription")
                    return ""
                audio_cfg = speechsdk.AudioConfig(filename=str(audio_file))
            elif isinstance(audio_input, bytes):
                stream = speechsdk.audio.PushAudioInputStream()
                stream.write(audio_input)
                stream.close()
                audio_cfg = speechsdk.AudioConfig(stream=stream)
            else:
                raise ValueError(f"Unsupported audio input type: {type(audio_input)}")

            # Language and recognition tuning
            self.speech_config_obj.speech_recognition_language = self.stt_language
            self.speech_config_obj.set_property(
                speechsdk.PropertyId.SpeechServiceConnection_InitialSilenceTimeoutMs, "15000"
            )
            self.speech_config_obj.set_property(
                speechsdk.PropertyId.SpeechServiceConnection_EndSilenceTimeoutMs, "5000"
            )
            self.speech_config_obj.set_property(
                speechsdk.PropertyId.Speech_SegmentationSilenceTimeoutMs, "3000"
            )

            recognizer = speechsdk.SpeechRecognizer(
                speech_config=self.speech_config_obj,
                audio_config=audio_cfg
            )

            logger.info("🎧 Starting Azure Speech recognition...")
            try:
                result = recognizer.recognize_once()
                if result.reason in (speechsdk.ResultReason.NoMatch, speechsdk.ResultReason.Canceled):
                    logger.info("🔄 Single recognition failed, trying chunk-based transcription...")
                    if audio_file is not None:
                        return self._chunk_audio_transcription(audio_file)
                    return ""
            except Exception as e:
                logger.warning(f"⚠️ Single recognition failed: {e}")
                if audio_file is not None:
                    return self._chunk_audio_transcription(audio_file)
                return ""

            if result.reason == speechsdk.ResultReason.RecognizedSpeech:
                text = (result.text or "").strip()
                if not text:
                    logger.warning("⚠️ Empty transcription result")
                    return ""
                words = len(text.split())
                min_words = self.config.get("speech", {}).get("min_words_threshold", 15)
                if words < min_words:
                    logger.warning(f"⚠️ Transcription too short ({words} words)")
                    return ""
                logger.info(f"📝 Transcribed {words} words")
                return text
            elif result.reason == speechsdk.ResultReason.NoMatch:
                logger.warning("⚠️ No speech could be recognized")
                return ""
            elif result.reason == speechsdk.ResultReason.Canceled:
                details = result.cancellation_details
                logger.error(f"❌ Recognition canceled: {details.reason}")
                if details.reason == speechsdk.CancellationReason.Error:
                    logger.error(f"❌ Error details: {details.error_details}")
                return ""
            else:
                logger.warning(f"⚠️ Unexpected recognition result: {result.reason}")
                return ""
        except Exception as e:
            logger.error(f"❌ Azure Speech transcription failed: {e}")
            return ""
    
    def _continuous_recognition(self, speech_recognizer) -> str:
        """
        Perform continuous recognition for longer audio files
        """
        import threading
        import time
        
        recognized_text = []
        done = threading.Event()
        
        def recognized_cb(evt):
            """Callback for when speech is recognized"""
            if evt.result.text:
                recognized_text.append(evt.result.text)
                logger.info(f"📝 Recognized segment: {evt.result.text[:50]}...")
        
        def session_stopped_cb(evt):
            """Callback for when session stops"""
            logger.info("🏁 Continuous recognition session stopped")
            done.set()
        
        def canceled_cb(evt):
            """Callback for when recognition is canceled"""
            logger.warning(f"⚠️ Continuous recognition canceled: {evt.reason}")
            if evt.reason == speechsdk.CancellationReason.Error:
                logger.error(f"❌ Error details: {evt.error_details}")
            done.set()
        
        # Connect callbacks
        speech_recognizer.recognized.connect(recognized_cb)
        speech_recognizer.session_stopped.connect(session_stopped_cb)
        speech_recognizer.canceled.connect(canceled_cb)
        
        try:
            # Start continuous recognition
            logger.info("🎧 Starting continuous recognition...")
            speech_recognizer.start_continuous_recognition()
            
            # Wait for completion with timeout
            timeout_seconds = 30  # Maximum wait time
            if done.wait(timeout=timeout_seconds):
                logger.info("✅ Continuous recognition completed")
            else:
                logger.warning(f"⚠️ Continuous recognition timed out after {timeout_seconds}s")
            
            # Stop recognition
            speech_recognizer.stop_continuous_recognition()
            
            # Combine all recognized text
            full_text = " ".join(recognized_text).strip()
            
            if full_text:
                word_count = len(full_text.split())
                logger.info(f"📝 Continuous recognition result: {word_count} words total")
                return full_text
            else:
                logger.warning("⚠️ No speech recognized in continuous mode")
                return ""
                
        except Exception as e:
            logger.error(f"❌ Continuous recognition failed: {e}")
            return ""
    
    def _chunk_audio_transcription(self, audio_file: Path) -> str:
        """
        Alternative approach: Split long audio into smaller chunks and transcribe each
        """
        import subprocess
        import tempfile
        
        try:
            logger.info("🔄 Trying chunk-based transcription...")
            
            # Create temporary directory for chunks
            chunk_dir = Path(tempfile.mkdtemp(prefix="audio_chunks_", dir="/tmp"))
            
            # Split audio into 30-second chunks
            chunk_duration = 30  # seconds
            chunk_files = []
            
            # Get audio duration first
            probe_cmd = [
                "ffprobe", "-v", "quiet", "-print_format", "json", 
                "-show_format", str(audio_file)
            ]
            probe_result = subprocess.run(probe_cmd, capture_output=True, text=True, timeout=10)
            
            if probe_result.returncode == 0:
                import json
                probe_data = json.loads(probe_result.stdout)
                duration = float(probe_data.get("format", {}).get("duration", 0))
                logger.info(f"📊 Audio duration: {duration:.1f} seconds")
                
                # Split into chunks
                num_chunks = int(duration / chunk_duration) + 1
                logger.info(f"🔪 Splitting into {num_chunks} chunks of {chunk_duration}s each")
                
                for i in range(num_chunks):
                    start_time = i * chunk_duration
                    chunk_file = chunk_dir / f"chunk_{i:03d}.wav"
                    
                    split_cmd = [
                        "ffmpeg", "-hide_banner", "-loglevel", "warning",
                        "-i", str(audio_file),
                        "-ss", str(start_time),
                        "-t", str(chunk_duration),
                        "-ac", "1", "-ar", "16000",
                        "-acodec", "pcm_s16le",
                        "-y", str(chunk_file)
                    ]
                    
                    result = subprocess.run(split_cmd, capture_output=True, timeout=30)
                    if result.returncode == 0 and chunk_file.exists():
                        chunk_files.append(chunk_file)
                
                # Transcribe each chunk
                all_transcriptions = []
                for chunk_file in chunk_files:
                    logger.info(f"🎤 Transcribing chunk: {chunk_file.name}")
                    
                    # Create new recognizer for each chunk
                    chunk_audio_config = speechsdk.AudioConfig(filename=str(chunk_file))
                    chunk_recognizer = speechsdk.SpeechRecognizer(
                        speech_config=self.speech_config_obj,
                        audio_config=chunk_audio_config
                    )
                    
                    try:
                        chunk_result = chunk_recognizer.recognize_once()
                        if chunk_result.reason == speechsdk.ResultReason.RecognizedSpeech:
                            if chunk_result.text.strip():
                                all_transcriptions.append(chunk_result.text.strip())
                                logger.info(f"✅ Chunk transcribed: {chunk_result.text[:50]}...")
                    except Exception as e:
                        logger.warning(f"⚠️ Chunk transcription failed: {e}")
                
                # Combine all transcriptions
                final_text = " ".join(all_transcriptions).strip()
                
                if final_text:
                    word_count = len(final_text.split())
                    logger.info(f"✅ Chunk-based transcription successful: {word_count} words total")
                    return final_text
                else:
                    logger.warning("⚠️ No speech found in any chunks")
                    return ""
            
        except Exception as e:
            logger.error(f"❌ Chunk-based transcription failed: {e}")
            return ""

    def speak_text(self, text: str, raw_pcm: bool = False) -> Optional[Path]:
        """
        Convert text to speech using Azure Speech Services
        
        Args:
            text: Text to convert to speech
            raw_pcm: If True, output raw PCM format for pipe injection
            
        Returns:
            Path to generated audio file (WAV or raw PCM format)
        """
        try:
            if not text or not text.strip():
                logger.warning("⚠️ Empty text provided for TTS")
                return None
            
            logger.info(f"🔊 Generating Azure TTS for: {text[:50]}...")
            
            # Create temporary directory for audio files
            tmpdir = Path(tempfile.mkdtemp(prefix="azure_tts_", dir="/tmp"))
            audio_file = tmpdir / ("tts.pcm" if raw_pcm else "tts.wav")
            
            # Configure speech synthesizer
            self.speech_config_obj.speech_synthesis_voice_name = self.tts_voice
            
            if raw_pcm:
                # Set raw PCM output for pipe injection
                self.speech_config_obj.set_speech_synthesis_output_format(
                    speechsdk.SpeechSynthesisOutputFormat.Raw16Khz16BitMonoPcm
                )
            else:
                # Set standard WAV output
                self.speech_config_obj.set_speech_synthesis_output_format(
                    speechsdk.SpeechSynthesisOutputFormat.Riff16Khz16BitMonoPcm
                )
            
            # Create audio output to file
            audio_config = speechsdk.audio.AudioOutputConfig(filename=str(audio_file))
            speech_synthesizer = speechsdk.SpeechSynthesizer(
                speech_config=self.speech_config_obj,
                audio_config=audio_config
            )
            
            # Perform speech synthesis
            result = speech_synthesizer.speak_text(text)
            
            # Process result
            if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
                # Check if file was created and has content
                if audio_file.exists() and audio_file.stat().st_size > 0:
                    file_size = audio_file.stat().st_size
                    logger.info(f"✅ Azure TTS successful: {file_size} bytes ({'PCM' if raw_pcm else 'WAV'})")
                    
                    if raw_pcm:
                        # Return raw PCM file directly for pipe injection
                        return audio_file
                    else:
                        # Apply audio processing for WAV files (volume boost, format conversion)
                        processed_wav = self._process_audio_file(audio_file)
                        return processed_wav
                else:
                    logger.error("❌ Azure TTS file was not created or is empty")
                    return None
                    
            elif result.reason == speechsdk.ResultReason.Canceled:
                cancellation = result.cancellation_details
                logger.error(f"❌ Speech synthesis canceled: {cancellation.reason}")
                if cancellation.reason == speechsdk.CancellationReason.Error:
                    logger.error(f"❌ Error details: {cancellation.error_details}")
                return None
            else:
                logger.warning(f"⚠️ Unexpected synthesis result: {result.reason}")
                return None
                
        except Exception as e:
            logger.error(f"❌ Azure Speech TTS failed: {e}")
            return None

    def _process_audio_file(self, wav_file: Path) -> Path:
        """
        Process audio file with volume boost and format conversion
        
        Args:
            wav_file: Input WAV file path
            
        Returns:
            Processed WAV file path
        """
        try:
            processed_wav = wav_file.parent / f"processed_{wav_file.name}"
            
            # Apply volume boost and ensure correct format
            subprocess.run([
                "ffmpeg", "-y", "-i", str(wav_file),
                "-ac", str(self.channels),
                "-ar", str(self.sample_rate),
                "-filter:a", "volume=2.0",  # Boost volume by 2x
                str(processed_wav)
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            # Replace original with processed version (handle Windows file locking)
            import time
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    if wav_file.exists():
                        wav_file.unlink()
                    processed_wav.rename(wav_file)
                    break
                except (OSError, PermissionError) as e:
                    if attempt < max_retries - 1:
                        logger.warning(f"⚠️ File operation retry {attempt + 1}: {e}")
                        time.sleep(0.5)
                    else:
                        logger.warning(f"⚠️ Could not replace original file, using processed: {e}")
                        return processed_wav
            
            logger.info(f"🔧 Audio processing completed: {wav_file}")
            return wav_file
            
        except Exception as e:
            logger.warning(f"⚠️ Audio processing failed, using original: {e}")
            return wav_file

    def test_connection(self) -> bool:
        """
        Test Azure Speech Services connection
        
        Returns:
            True if connection is successful, False otherwise
        """
        try:
            logger.info("🔍 Testing Azure Speech Services connection...")
            
            # Test TTS with a simple phrase
            test_text = "Testing Azure Speech Services connection."
            result_file = self.speak_text(test_text)
            
            if result_file and result_file.exists():
                # Clean up test file with retry logic for Windows
                import time
                max_retries = 3
                for attempt in range(max_retries):
                    try:
                        if result_file.exists():
                            result_file.unlink()
                        if result_file.parent.exists() and not any(result_file.parent.iterdir()):
                            result_file.parent.rmdir()
                        break
                    except (OSError, PermissionError) as e:
                        if attempt < max_retries - 1:
                            logger.warning(f"⚠️ Cleanup retry {attempt + 1}: {e}")
                            time.sleep(1)
                        else:
                            logger.warning(f"⚠️ Could not clean up test files: {e}")
                
                logger.info("✅ Azure Speech Services connection test successful")
                return True
            else:
                logger.error("❌ Azure Speech Services connection test failed")
                return False
                
        except Exception as e:
            logger.error(f"❌ Azure Speech Services connection test error: {e}")
            return False

# Whisper language mapping removed; using stt_language from config
