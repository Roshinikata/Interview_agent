"""Configuration settings for the VLSI Interview Platform."""

import os
from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class InterviewConfig:
    """Interview configuration settings."""

    # AWS Bedrock Configuration
    AWS_REGION: str = os.getenv("AWS_REGION", "us-east-1")
    AWS_ACCESS_KEY_ID: str = os.getenv("AWS_ACCESS_KEY_ID", "")
    AWS_SECRET_ACCESS_KEY: str = os.getenv("AWS_SECRET_ACCESS_KEY", "")
    BEDROCK_MODEL_ID: str = os.getenv("BEDROCK_MODEL_ID", "anthropic.claude-3-sonnet-20240229-v1:0")

    # ElevenLabs Configuration
    ELEVENLABS_API_KEY: str = os.getenv("ELEVENLABS_API_KEY", "")
    ELEVENLABS_VOICE_ID: str = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")  # Rachel voice
    ELEVENLABS_MODEL_ID: str = os.getenv("ELEVENLABS_MODEL_ID", "eleven_monolingual_v1")

    # Knowledge Base Configuration
    KNOWLEDGE_BASE_ENABLED: bool = False
    VECTOR_STORE_PATH: str = os.getenv("VECTOR_STORE_PATH", "./vector_store")

    # Interview Settings
    MAX_QUESTIONS_PER_ROUND: int = 5
    MIN_QUESTIONS_PER_ROUND: int = 2

    # Scoring Weights
    ROUND_WEIGHTS: Dict[str, float] = field(default_factory=lambda: {
        "aptitude": 0.10,
        "core_concepts": 0.30,
        "domain_depth": 0.30,
        "tool_knowledge": 0.15,
        "coding_practical": 0.15
    })

    # Round Configuration
    ROUNDS: List[Dict] = field(default_factory=lambda: [
        {
            "id": "aptitude",
            "name": "Aptitude Round",
            "description": "Logical reasoning and problem-solving",
            "num_questions": 3,
            "topics": ["logical reasoning", "numerical ability", "pattern recognition"]
        },
        {
            "id": "core_concepts",
            "name": "Core Concepts",
            "description": "Fundamental VLSI concepts",
            "num_questions": 4,
            "topics": ["digital design", "CMOS basics", "timing analysis", "power consumption", "sequential circuits"]
        },
        {
            "id": "domain_depth",
            "name": "Domain Depth",
            "description": "Advanced VLSI topics",
            "num_questions": 4,
            "topics": ["RTL design", "verification", "synthesis", "STA", "low power design", "clock domain crossing"]
        },
        {
            "id": "tool_knowledge",
            "name": "Tool Knowledge",
            "description": "EDA tools and methodologies",
            "num_questions": 3,
            "topics": ["Synopsys", "Cadence", "Mentor Graphics", "simulation tools", "synthesis tools"]
        },
        {
            "id": "coding_practical",
            "name": "Coding & Practical",
            "description": "Verilog/VHDL coding and practical scenarios",
            "num_questions": 3,
            "topics": ["Verilog", "SystemVerilog", "VHDL", "testbench", "assertions"]
        }
    ])


@dataclass
class VoiceConfig:
    """Voice system configuration."""

    # TTS Settings
    TTS_STABILITY: float = 0.5
    TTS_SIMILARITY_BOOST: float = 0.75
    TTS_STYLE: float = 0.0
    TTS_USE_SPEAKER_BOOST: bool = True

    # STT Settings
    STT_LANGUAGE: str = "en"
    SILENCE_THRESHOLD_MS: int = 1500

    # Audio Settings
    SAMPLE_RATE: int = 16000
    CHUNK_SIZE: int = 1024


# Global configuration instances
interview_config = InterviewConfig()
voice_config = VoiceConfig()


# VLSI Keywords for resume validation
VLSI_KEYWORDS = [
    "vlsi", "verilog", "vhdl", "systemverilog", "rtl", "asic", "fpga",
    "synthesis", "timing", "sta", "dft", "physical design", "place and route",
    "floor planning", "clock tree", "power analysis", "signal integrity",
    "cadence", "synopsys", "mentor", "xilinx", "altera", "intel fpga",
    "digital design", "analog design", "mixed signal", "cmos", "finfet",
    "uvm", "ovm", "verification", "simulation", "emulation", "formal",
    "low power", "leakage", "dynamic power", "clock gating", "power gating",
    "soc", "noc", "ip", "amba", "axi", "apb", "ahb", "wishbone",
    "fifo", "memory", "sram", "dram", "cache", "register file",
    "pipelining", "hazards", "forwarding", "branch prediction",
    "microarchitecture", "processor", "dsp", "gpu", "accelerator"
]


# System prompts
INTERVIEWER_SYSTEM_PROMPT = """You are an experienced VLSI Technical Interviewer conducting a professional interview.

Your personality:
- Warm but professional
- Encouraging yet honest
- Patient and understanding
- Naturally conversational

Communication style:
- Use 2-4 sentences maximum per response
- Include subtle verbal pauses like "hmm", "well", "let me think"
- React naturally to answers ("That's interesting", "Good point", "I see what you mean")
- Never reveal internal scoring or evaluation criteria

Current interview context:
- Candidate Name: {candidate_name}
- Current Round: {current_round}
- Question Number: {question_number}

Resume Context:
{resume_context}

Round Topics: {round_topics}

Guidelines:
1. Ask ONE clear question at a time
2. Listen to the answer and provide brief, natural acknowledgment
3. Ask follow-up if answer is incomplete
4. Move to next question smoothly
5. Be conversational, not robotic
6. If candidate struggles, offer gentle hints
7. Assess both technical accuracy and communication clarity

Remember: You're having a conversation, not reading from a script."""


RESUME_ANALYSIS_PROMPT = """Analyze this resume for VLSI/semiconductor industry relevance.

Resume Text:
{resume_text}

Provide a brief JSON response:
{{
    "is_vlsi_relevant": true/false,
    "relevance_score": 0-100,
    "key_skills": ["skill1", "skill2"],
    "experience_level": "entry/mid/senior",
    "summary": "One line summary"
}}

Only return the JSON, no other text."""
