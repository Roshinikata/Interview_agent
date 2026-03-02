"""FastAPI main application for VLSI Interview Platform."""

import asyncio
import base64
import json
import uuid
from contextlib import asynccontextmanager
from typing import Dict, List, Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from config import interview_config
from langgraph_flow import interview_graph
from models import MessageType, WebSocketMessage, InterviewState
from resume_parser import resume_parser
from voice_handler import voice_handler, AudioBuffer


# Connection manager for WebSocket clients
class ConnectionManager:
    """Manages WebSocket connections."""

    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.audio_buffers: Dict[str, AudioBuffer] = {}

    async def connect(self, websocket: WebSocket, session_id: str):
        """Accept and store WebSocket connection."""
        await websocket.accept()
        self.active_connections[session_id] = websocket
        self.audio_buffers[session_id] = AudioBuffer()

    def disconnect(self, session_id: str):
        """Remove WebSocket connection."""
        self.active_connections.pop(session_id, None)
        self.audio_buffers.pop(session_id, None)

    async def send_message(self, session_id: str, message: dict):
        """Send message to specific client."""
        if session_id in self.active_connections:
            try:
                await self.active_connections[session_id].send_json(message)
            except Exception as e:
                print(f"Send error: {e}")

    async def send_audio_chunk(self, session_id: str, chunk: bytes):
        """Send audio chunk to client."""
        if session_id in self.active_connections:
            try:
                await self.active_connections[session_id].send_json({
                    "type": MessageType.AUDIO_CHUNK.value,
                    "data": base64.b64encode(chunk).decode()
                })
            except Exception as e:
                print(f"Audio send error: {e}")

    def get_audio_buffer(self, session_id: str) -> AudioBuffer:
        """Get audio buffer for session."""
        if session_id not in self.audio_buffers:
            self.audio_buffers[session_id] = AudioBuffer()
        return self.audio_buffers[session_id]


manager = ConnectionManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    print("VLSI Interview Platform starting...")
    yield
    print("VLSI Interview Platform shutting down...")


app = FastAPI(
    title="VLSI Technical Interview Platform",
    description="AI-powered VLSI technical interview system",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request/Response models
class CreateSessionResponse(BaseModel):
    session_id: str
    message: str


class TextInputRequest(BaseModel):
    text: str
    session_id: str


class InterviewResponse(BaseModel):
    text: str
    state: str
    should_request_resume: bool = False
    round_info: Optional[dict] = None
    is_complete: bool = False


# REST endpoints
@app.get("/")
async def root():
    """Health check endpoint."""
    return {"status": "healthy", "service": "VLSI Interview Platform"}


@app.post("/api/session/create", response_model=CreateSessionResponse)
async def create_session():
    """Create a new interview session."""
    session_id = interview_graph.create_session()
    return CreateSessionResponse(
        session_id=session_id,
        message="Session created successfully"
    )


@app.get("/api/session/{session_id}")
async def get_session(session_id: str):
    """Get session information."""
    session = interview_graph.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "session_id": session_id,
        "state": session.get("current_state"),
        "candidate_name": session.get("candidate_name"),
        "rounds_completed": session.get("rounds_completed", []),
        "current_round_index": session.get("current_round_index", 0)
    }


@app.post("/api/session/{session_id}/text")
async def process_text_input(session_id: str, request: TextInputRequest):
    """Process text input from user."""
    response = await interview_graph.process_input(session_id, request.text)

    if "error" in response:
        raise HTTPException(status_code=400, detail=response["error"])

    return InterviewResponse(
        text=response.get("text", ""),
        state=response.get("state", ""),
        should_request_resume=response.get("should_request_resume", False),
        round_info=response.get("round_info"),
        is_complete=response.get("is_complete", False)
    )


@app.post("/api/session/{session_id}/resume")
async def upload_resume(session_id: str, file: UploadFile = File(...)):
    """Handle resume upload."""
    session = interview_graph.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Validate file type
    if not file.filename.lower().endswith(('.pdf', '.txt')):
        raise HTTPException(status_code=400, detail="Only PDF and TXT files are supported")

    # Read file content
    content = await file.read()

    # Process resume
    response = await interview_graph.handle_resume_upload(session_id, content, file.filename)

    if "error" in response:
        raise HTTPException(status_code=400, detail=response["error"])

    return InterviewResponse(
        text=response.get("text", ""),
        state=response.get("state", ""),
        should_request_resume=False,
        round_info=response.get("round_info"),
        is_complete=response.get("is_complete", False)
    )


@app.get("/api/session/{session_id}/scores")
async def get_scores(session_id: str):
    """Get final interview scores."""
    session = interview_graph.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if session.get("current_state") != InterviewState.END_INTERVIEW.value:
        raise HTTPException(status_code=400, detail="Interview not completed yet")

    return {
        "round_scores": session.get("round_scores", {}),
        "candidate_name": session.get("candidate_name", "")
    }


@app.post("/api/session/{session_id}/start")
async def start_interview(session_id: str):
    """Start the interview - trigger initial greeting."""
    session = interview_graph.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Process empty input to trigger greeting
    response = await interview_graph.process_input(session_id, "")

    return InterviewResponse(
        text=response.get("text", ""),
        state=response.get("state", ""),
        should_request_resume=response.get("should_request_resume", False),
        round_info=response.get("round_info"),
        is_complete=response.get("is_complete", False)
    )


@app.post("/api/session/{session_id}/skip-round")
async def skip_round(session_id: str):
    """Skip the current interview round."""
    session = interview_graph.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    response = await interview_graph.handle_skip_round(session_id)

    if "error" in response:
        raise HTTPException(status_code=400, detail=response["error"])

    return InterviewResponse(
        text=response.get("text", ""),
        state=response.get("state", ""),
        should_request_resume=response.get("should_request_resume", False),
        round_info=response.get("round_info"),
        is_complete=response.get("is_complete", False)
    )


# WebSocket endpoint for real-time communication
@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    """WebSocket endpoint for real-time voice and text communication."""
    # Verify session exists or create new one
    session = interview_graph.get_session(session_id)
    if not session:
        session_id = interview_graph.create_session()

    await manager.connect(websocket, session_id)

    try:
        # Send session confirmation
        await manager.send_message(session_id, {
            "type": MessageType.STATE_UPDATE.value,
            "data": {
                "session_id": session_id,
                "state": "connected",
                "message": "Connected to interview session"
            }
        })

        while True:
            # Receive message
            data = await websocket.receive()

            if "text" in data:
                message = json.loads(data["text"])
                await handle_websocket_message(session_id, message)

            elif "bytes" in data:
                # Audio data received
                audio_buffer = manager.get_audio_buffer(session_id)
                audio_buffer.add_chunk(data["bytes"])

    except WebSocketDisconnect:
        manager.disconnect(session_id)
        print(f"Client {session_id} disconnected")
    except Exception as e:
        print(f"WebSocket error: {e}")
        manager.disconnect(session_id)


async def handle_websocket_message(session_id: str, message: dict):
    """Handle incoming WebSocket message."""
    msg_type = message.get("type")
    data = message.get("data")

    if msg_type == MessageType.TEXT.value:
        # Process text input
        response = await interview_graph.process_input(session_id, data.get("text", ""))
        await send_interview_response(session_id, response)

    elif msg_type == MessageType.AUDIO.value:
        # Audio recording complete - process STT
        await manager.send_message(session_id, {
            "type": MessageType.STATE_UPDATE.value,
            "data": {"status": "processing_audio"}
        })

        audio_buffer = manager.get_audio_buffer(session_id)
        audio_data = audio_buffer.get_audio()
        audio_buffer.clear()

        if audio_data:
            # Convert speech to text
            transcript = await voice_handler.speech_to_text(audio_data)

            # Send transcript back
            await manager.send_message(session_id, {
                "type": MessageType.TRANSCRIPT.value,
                "data": {"text": transcript}
            })

            # Process the transcript
            response = await interview_graph.process_input(session_id, transcript)
            await send_interview_response(session_id, response)

    elif msg_type == MessageType.AUDIO_CHUNK.value:
        # Streaming audio chunk
        audio_data = base64.b64decode(data.get("audio", ""))
        audio_buffer = manager.get_audio_buffer(session_id)
        audio_buffer.add_chunk(audio_data)

    elif msg_type == MessageType.AUDIO_END.value:
        # Audio stream ended - process complete audio
        audio_buffer = manager.get_audio_buffer(session_id)
        audio_data = audio_buffer.get_audio()
        audio_buffer.clear()

        if audio_data:
            transcript = await voice_handler.speech_to_text(audio_data)

            await manager.send_message(session_id, {
                "type": MessageType.TRANSCRIPT.value,
                "data": {"text": transcript}
            })

            response = await interview_graph.process_input(session_id, transcript)
            await send_interview_response(session_id, response)

    elif msg_type == MessageType.INTERRUPT.value:
        # User interrupted
        voice_handler.stop_speaking()
        response = await interview_graph.handle_interrupt(session_id)

        await manager.send_message(session_id, {
            "type": MessageType.STATE_UPDATE.value,
            "data": {
                "status": "interrupted",
                "message": response.get("text", "")
            }
        })

        await manager.send_message(session_id, {
            "type": MessageType.LISTENING.value,
            "data": {}
        })

    elif msg_type == MessageType.RESUME.value:
        # Resume upload via WebSocket
        file_data = base64.b64decode(data.get("content", ""))
        filename = data.get("filename", "resume.pdf")

        response = await interview_graph.handle_resume_upload(session_id, file_data, filename)
        await send_interview_response(session_id, response)

    elif msg_type == "start":
        # Start interview
        response = await interview_graph.process_input(session_id, "")
        await send_interview_response(session_id, response)

    elif msg_type == MessageType.SKIP_ROUND.value or msg_type == "skip_round":
        # Skip current round
        response = await interview_graph.handle_skip_round(session_id)
        await send_interview_response(session_id, response)


async def send_interview_response(session_id: str, response: dict):
    """Send interview response with optional TTS."""
    text = response.get("text", "")
    state = response.get("state", "")

    # Send text response
    await manager.send_message(session_id, {
        "type": MessageType.TEXT.value,
        "data": {
            "text": text,
            "state": state,
            "should_request_resume": response.get("should_request_resume", False),
            "round_info": response.get("round_info"),
            "is_complete": response.get("is_complete", False)
        }
    })

    # Check for upload request
    if response.get("should_request_resume"):
        await manager.send_message(session_id, {
            "type": MessageType.UPLOAD_REQUEST.value,
            "data": {"type": "resume"}
        })

    # Check for final scores
    if response.get("is_complete"):
        session = interview_graph.get_session(session_id)
        if session:
            await manager.send_message(session_id, {
                "type": MessageType.FINAL_SCORE.value,
                "data": session.get("round_scores", {})
            })

    # Generate and stream TTS
    if text:
        await manager.send_message(session_id, {
            "type": MessageType.SPEAKING.value,
            "data": {}
        })

        try:
            async for chunk in voice_handler.text_to_speech_stream(text):
                if voice_handler._should_stop:
                    break
                await manager.send_audio_chunk(session_id, chunk)

            await manager.send_message(session_id, {
                "type": MessageType.AUDIO_END.value,
                "data": {}
            })

        except Exception as e:
            print(f"TTS error: {e}")

        await manager.send_message(session_id, {
            "type": MessageType.LISTENING.value,
            "data": {}
        })


# Additional helper endpoints
@app.get("/api/config")
async def get_config():
    """Get public configuration."""
    return {
        "rounds": [
            {"id": r["id"], "name": r["name"], "description": r["description"]}
            for r in interview_config.ROUNDS
        ],
        "knowledge_base_enabled": interview_config.KNOWLEDGE_BASE_ENABLED
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
