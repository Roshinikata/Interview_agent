"""Voice handling with ElevenLabs TTS and STT."""

import asyncio
import base64
import io
import json
from typing import AsyncGenerator, Callable, Optional

import httpx
import websockets

from config import interview_config, voice_config


class VoiceHandler:
    """Handles ElevenLabs TTS and STT operations."""

    def __init__(self):
        """Initialize voice handler."""
        self.api_key = interview_config.ELEVENLABS_API_KEY
        self.voice_id = interview_config.ELEVENLABS_VOICE_ID
        self.model_id = interview_config.ELEVENLABS_MODEL_ID
        self.base_url = "https://api.elevenlabs.io/v1"
        self._is_speaking = False
        self._should_stop = False

    @property
    def is_speaking(self) -> bool:
        """Check if currently speaking."""
        return self._is_speaking

    def stop_speaking(self):
        """Signal to stop speaking."""
        self._should_stop = True
        self._is_speaking = False

    def reset(self):
        """Reset state for new utterance."""
        self._should_stop = False
        self._is_speaking = False

    async def text_to_speech_stream(
        self,
        text: str,
        on_chunk: Optional[Callable[[bytes], None]] = None
    ) -> AsyncGenerator[bytes, None]:
        """Stream TTS audio chunks from ElevenLabs."""
        self.reset()
        self._is_speaking = True

        url = f"{self.base_url}/text-to-speech/{self.voice_id}/stream"

        headers = {
            "Accept": "audio/mpeg",
            "Content-Type": "application/json",
            "xi-api-key": self.api_key
        }

        payload = {
            "text": text,
            "model_id": self.model_id,
            "voice_settings": {
                "stability": voice_config.TTS_STABILITY,
                "similarity_boost": voice_config.TTS_SIMILARITY_BOOST,
                "style": voice_config.TTS_STYLE,
                "use_speaker_boost": voice_config.TTS_USE_SPEAKER_BOOST
            }
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                async with client.stream("POST", url, headers=headers, json=payload) as response:
                    response.raise_for_status()

                    async for chunk in response.aiter_bytes(chunk_size=voice_config.CHUNK_SIZE):
                        if self._should_stop:
                            break

                        if on_chunk:
                            on_chunk(chunk)

                        yield chunk

        except httpx.HTTPError as e:
            print(f"TTS HTTP error: {e}")
            raise
        except Exception as e:
            print(f"TTS error: {e}")
            raise
        finally:
            self._is_speaking = False

    async def text_to_speech_full(self, text: str) -> bytes:
        """Get complete TTS audio (non-streaming)."""
        url = f"{self.base_url}/text-to-speech/{self.voice_id}"

        headers = {
            "Accept": "audio/mpeg",
            "Content-Type": "application/json",
            "xi-api-key": self.api_key
        }

        payload = {
            "text": text,
            "model_id": self.model_id,
            "voice_settings": {
                "stability": voice_config.TTS_STABILITY,
                "similarity_boost": voice_config.TTS_SIMILARITY_BOOST
            }
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            return response.content

    async def speech_to_text(self, audio_data: bytes) -> str:
        """Convert speech to text using ElevenLabs STT."""
        url = f"{self.base_url}/speech-to-text"

        headers = {
            "xi-api-key": self.api_key
        }

        # ElevenLabs expects multipart form data
        files = {
            "audio": ("audio.webm", audio_data, "audio/webm")
        }

        data = {
            "model_id": "scribe_v1"  # ElevenLabs STT model
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    url,
                    headers=headers,
                    files=files,
                    data=data
                )
                response.raise_for_status()
                result = response.json()
                return result.get("text", "")

        except httpx.HTTPError as e:
            print(f"STT HTTP error: {e}")
            # Fallback: try alternative endpoint
            return await self._stt_fallback(audio_data)
        except Exception as e:
            print(f"STT error: {e}")
            return ""

    async def _stt_fallback(self, audio_data: bytes) -> str:
        """Fallback STT method."""
        # Try the websocket-based approach
        try:
            return await self.speech_to_text_websocket(audio_data)
        except Exception:
            return ""

    async def speech_to_text_websocket(self, audio_data: bytes) -> str:
        """WebSocket-based STT for real-time transcription."""
        ws_url = f"wss://api.elevenlabs.io/v1/speech-to-text/websocket"

        try:
            async with websockets.connect(
                ws_url,
                extra_headers={"xi-api-key": self.api_key}
            ) as ws:
                # Send configuration
                await ws.send(json.dumps({
                    "type": "config",
                    "language": voice_config.STT_LANGUAGE,
                    "encoding": "webm"
                }))

                # Send audio data in chunks
                chunk_size = 4096
                for i in range(0, len(audio_data), chunk_size):
                    chunk = audio_data[i:i + chunk_size]
                    await ws.send(chunk)

                # Signal end of audio
                await ws.send(json.dumps({"type": "end"}))

                # Collect transcription
                transcription = ""
                async for message in ws:
                    data = json.loads(message)
                    if data.get("type") == "transcript":
                        transcription += data.get("text", "")
                    elif data.get("type") == "final":
                        break

                return transcription

        except Exception as e:
            print(f"WebSocket STT error: {e}")
            return ""

    async def stream_stt_realtime(
        self,
        audio_stream: AsyncGenerator[bytes, None],
        on_transcript: Callable[[str, bool], None]
    ):
        """Real-time streaming STT with interim results."""
        ws_url = "wss://api.elevenlabs.io/v1/speech-to-text/websocket"

        try:
            async with websockets.connect(
                ws_url,
                extra_headers={"xi-api-key": self.api_key}
            ) as ws:
                # Configure
                await ws.send(json.dumps({
                    "type": "config",
                    "language": voice_config.STT_LANGUAGE,
                    "interim_results": True
                }))

                # Send audio chunks
                async def send_audio():
                    async for chunk in audio_stream:
                        await ws.send(chunk)
                    await ws.send(json.dumps({"type": "end"}))

                # Receive transcripts
                async def receive_transcripts():
                    async for message in ws:
                        data = json.loads(message)
                        if data.get("type") == "interim":
                            on_transcript(data.get("text", ""), False)
                        elif data.get("type") == "final":
                            on_transcript(data.get("text", ""), True)
                            break

                await asyncio.gather(send_audio(), receive_transcripts())

        except Exception as e:
            print(f"Realtime STT error: {e}")


class AudioBuffer:
    """Buffer for accumulating audio chunks."""

    def __init__(self):
        """Initialize audio buffer."""
        self.chunks: list = []
        self.total_duration: float = 0

    def add_chunk(self, chunk: bytes):
        """Add audio chunk to buffer."""
        self.chunks.append(chunk)

    def get_audio(self) -> bytes:
        """Get complete audio data."""
        return b"".join(self.chunks)

    def clear(self):
        """Clear the buffer."""
        self.chunks = []
        self.total_duration = 0

    def is_empty(self) -> bool:
        """Check if buffer is empty."""
        return len(self.chunks) == 0


# Global instance
voice_handler = VoiceHandler()
