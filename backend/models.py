"""Pydantic models for the VLSI Interview Platform."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from datetime import datetime


class InterviewState(str, Enum):
    """Interview state machine states."""
    GREETING = "greeting"
    ASK_NAME = "ask_name"
    ASK_RESUME = "ask_resume"
    RESUME_VALIDATION = "resume_validation"
    ROUND_SELECTION = "round_selection"
    CONDUCT_ROUND = "conduct_round"
    ROUND_FEEDBACK = "round_feedback"
    NEXT_ROUND = "next_round"
    FINAL_EVALUATION = "final_evaluation"
    END_INTERVIEW = "end_interview"
    INTERRUPTED = "interrupted"


class MessageType(str, Enum):
    """WebSocket message types."""
    TEXT = "text"
    AUDIO = "audio"
    AUDIO_CHUNK = "audio_chunk"
    AUDIO_END = "audio_end"
    RESUME = "resume"
    INTERRUPT = "interrupt"
    STATE_UPDATE = "state_update"
    ROUND_SCORE = "round_score"
    FINAL_SCORE = "final_score"
    ERROR = "error"
    UPLOAD_REQUEST = "upload_request"
    TRANSCRIPT = "transcript"
    LISTENING = "listening"
    SPEAKING = "speaking"
    SKIP_ROUND = "skip_round"


class QuestionResponse(BaseModel):
    """Model for question and response pair."""
    question: str
    response: str
    score: float = 0.0
    feedback: str = ""
    follow_up_asked: bool = False


class RoundScore(BaseModel):
    """Model for round scoring."""
    round_id: str
    round_name: str
    questions_asked: int
    questions_answered: int
    technical_score: float = 0.0
    communication_score: float = 0.0
    total_score: float = 0.0
    strengths: List[str] = Field(default_factory=list)
    weaknesses: List[str] = Field(default_factory=list)
    qa_pairs: List[QuestionResponse] = Field(default_factory=list)


class ResumeData(BaseModel):
    """Model for parsed resume data."""
    raw_text: str
    is_vlsi_relevant: bool = False
    relevance_score: float = 0.0
    key_skills: List[str] = Field(default_factory=list)
    experience_level: str = "unknown"
    summary: str = ""


class InterviewSession(BaseModel):
    """Complete interview session state."""
    session_id: str
    candidate_name: str = ""
    current_state: InterviewState = InterviewState.GREETING
    previous_state: Optional[InterviewState] = None
    resume_data: Optional[ResumeData] = None
    current_round_index: int = 0
    current_question_index: int = 0
    rounds_completed: List[str] = Field(default_factory=list)
    round_scores: Dict[str, RoundScore] = Field(default_factory=dict)
    conversation_history: List[Dict[str, str]] = Field(default_factory=list)
    final_score: Optional[Dict[str, Any]] = None
    is_interrupted: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        use_enum_values = True


class WebSocketMessage(BaseModel):
    """WebSocket message format."""
    type: MessageType
    data: Any
    session_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        use_enum_values = True


class TextInput(BaseModel):
    """Text input from user."""
    text: str
    session_id: str


class AudioInput(BaseModel):
    """Audio input metadata."""
    session_id: str
    format: str = "webm"
    sample_rate: int = 16000


class ResumeUpload(BaseModel):
    """Resume upload metadata."""
    filename: str
    content_type: str
    session_id: str


class InterviewResponse(BaseModel):
    """Response from the interview system."""
    text: str
    state: InterviewState
    should_request_resume: bool = False
    round_complete: bool = False
    interview_complete: bool = False
    current_round: Optional[str] = None
    round_progress: Optional[Dict[str, Any]] = None

    class Config:
        use_enum_values = True


class FinalEvaluation(BaseModel):
    """Final interview evaluation."""
    candidate_name: str
    overall_score: float
    weighted_score: float
    communication_score: float
    round_breakdown: Dict[str, RoundScore]
    strengths: List[str]
    weaknesses: List[str]
    recommendation: str
    summary: str


class LangGraphState(BaseModel):
    """State for LangGraph workflow."""
    session: InterviewSession
    current_message: str = ""
    pending_response: str = ""
    should_speak: bool = True
    awaiting_input: bool = False
    error: Optional[str] = None

    class Config:
        arbitrary_types_allowed = True
