# VLSI Technical Interview Platform

An AI-powered VLSI technical interview platform with voice interaction, real-time scoring, and comprehensive feedback.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        Flutter Frontend                          │
│  ┌───────────┐  ┌─────────────┐  ┌──────────────┐               │
│  │   Voice   │  │   WebSocket │  │    UI/UX     │               │
│  │  Service  │  │   Service   │  │  Components  │               │
│  └─────┬─────┘  └──────┬──────┘  └──────────────┘               │
│        │               │                                         │
└────────┼───────────────┼────────────────────────────────────────┘
         │               │
         │    WebSocket  │
         │               │
┌────────┼───────────────┼────────────────────────────────────────┐
│        │               │         FastAPI Backend                 │
│  ┌─────▼─────┐  ┌──────▼──────┐                                 │
│  │   Voice   │  │  WebSocket  │                                 │
│  │  Handler  │  │   Handler   │                                 │
│  └─────┬─────┘  └──────┬──────┘                                 │
│        │               │                                         │
│        └───────┬───────┘                                         │
│                │                                                 │
│         ┌──────▼──────┐                                         │
│         │  LangGraph  │                                         │
│         │  Interview  │                                         │
│         │    Flow     │                                         │
│         └──────┬──────┘                                         │
│                │                                                 │
│   ┌────────────┼────────────┐                                   │
│   │            │            │                                   │
│ ┌─▼──┐  ┌──────▼─────┐  ┌───▼────┐                             │
│ │AWS │  │  Scoring   │  │ Resume │                             │
│ │Bed │  │  Engine    │  │ Parser │                             │
│ │rock│  └────────────┘  └────────┘                             │
│ └────┘                                                          │
└─────────────────────────────────────────────────────────────────┘
```

## Features

- **5-Round Technical Assessment**
  - Aptitude (10%)
  - Core Concepts (30%)
  - Domain Depth (30%)
  - Tool Knowledge (15%)
  - Coding/Practical (15%)

- **Voice Interaction**
  - ElevenLabs TTS for natural speech
  - ElevenLabs STT for transcription
  - Real-time interruption support

- **Resume Analysis**
  - PDF and TXT support
  - VLSI relevance validation
  - Experience level detection

- **Scoring System**
  - Weighted category scores
  - Communication assessment
  - Strength/weakness analysis
  - Hiring recommendation

## Prerequisites

- Python 3.10+
- Flutter 3.0+
- AWS Account with Bedrock access
- ElevenLabs API key

## Backend Setup

1. Navigate to backend directory:
```bash
cd backend
```

2. Create virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
.\venv\Scripts\activate  # Windows
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Configure environment variables:
```bash
cp .env.example .env
# Edit .env with your credentials
```

5. Run the server:
```bash
python main.py
# or
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

## Frontend Setup

1. Navigate to frontend directory:
```bash
cd frontend
```

2. Get Flutter dependencies:
```bash
flutter pub get
```

3. Run the app:
```bash
# For web
flutter run -d chrome

# For mobile
flutter run

# For desktop
flutter run -d windows  # or macos/linux
```

## Configuration

### Backend Configuration (`backend/config.py`)

```python
# Scoring weights
ROUND_WEIGHTS = {
    "aptitude": 0.10,
    "core_concepts": 0.30,
    "domain_depth": 0.30,
    "tool_knowledge": 0.15,
    "coding_practical": 0.15
}

# Knowledge base (RAG-ready)
KNOWLEDGE_BASE_ENABLED = False  # Set to True when RAG is configured
```

### Environment Variables

| Variable | Description |
|----------|-------------|
| AWS_REGION | AWS region for Bedrock |
| AWS_ACCESS_KEY_ID | AWS access key |
| AWS_SECRET_ACCESS_KEY | AWS secret key |
| BEDROCK_MODEL_ID | Claude model ID |
| ELEVENLABS_API_KEY | ElevenLabs API key |
| ELEVENLABS_VOICE_ID | Voice ID for TTS |

## API Endpoints

### REST Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/session/create | Create new interview session |
| GET | /api/session/{id} | Get session info |
| POST | /api/session/{id}/text | Send text input |
| POST | /api/session/{id}/resume | Upload resume |
| GET | /api/session/{id}/scores | Get final scores |
| POST | /api/session/{id}/start | Start interview |

### WebSocket

Connect to `/ws/{session_id}` for real-time communication.

Message Types:
- `text` - Text input/output
- `audio` - Audio data
- `audio_chunk` - Streaming audio
- `interrupt` - User interruption
- `resume` - Resume upload
- `state_update` - Interview state changes

## Interview Flow (LangGraph)

```
┌─────────┐    ┌──────────┐    ┌────────────┐    ┌─────────────────┐
│Greeting │───▶│ Ask Name │───▶│ Ask Resume │───▶│Resume Validation│
└─────────┘    └──────────┘    └────────────┘    └────────┬────────┘
                                                          │
                              ┌───────────────────────────┘
                              ▼
                    ┌─────────────────┐
                    │ Round Selection │◀────────────────┐
                    └────────┬────────┘                 │
                             │                          │
                             ▼                          │
                    ┌─────────────────┐                 │
                    │  Conduct Round  │                 │
                    └────────┬────────┘                 │
                             │                          │
                             ▼                          │
                    ┌─────────────────┐                 │
                    │ Round Feedback  │                 │
                    └────────┬────────┘                 │
                             │                          │
                             ▼                          │
                    ┌─────────────────┐    ┌────────────┤
                    │   Next Round    │───▶│More Rounds?│
                    └────────┬────────┘    └────────────┘
                             │ No
                             ▼
                    ┌─────────────────┐
                    │Final Evaluation │
                    └────────┬────────┘
                             │
                             ▼
                    ┌─────────────────┐
                    │  End Interview  │
                    └─────────────────┘
```

## Project Structure

```
voice_agent/
├── backend/
│   ├── main.py              # FastAPI application
│   ├── langgraph_flow.py    # Interview state machine
│   ├── scoring_engine.py    # Scoring logic
│   ├── resume_parser.py     # Resume processing
│   ├── voice_handler.py     # ElevenLabs integration
│   ├── config.py            # Configuration
│   ├── models.py            # Pydantic models
│   ├── requirements.txt     # Python dependencies
│   └── .env.example         # Environment template
│
├── frontend/
│   ├── lib/
│   │   ├── main.dart
│   │   ├── models/
│   │   │   └── interview_models.dart
│   │   ├── services/
│   │   │   ├── api_service.dart
│   │   │   ├── websocket_service.dart
│   │   │   ├── voice_service.dart
│   │   │   └── interview_provider.dart
│   │   ├── screens/
│   │   │   ├── interview_screen.dart
│   │   │   └── score_screen.dart
│   │   └── widgets/
│   │       ├── chat_bubble.dart
│   │       ├── input_area.dart
│   │       ├── progress_indicator.dart
│   │       ├── resume_upload_widget.dart
│   │       └── speaking_indicator.dart
│   └── pubspec.yaml
│
└── README.md
```

## Troubleshooting

### Backend Issues

1. **Bedrock Connection Error**
   - Verify AWS credentials
   - Check region and model ID
   - Ensure Bedrock access is enabled

2. **ElevenLabs Error**
   - Verify API key
   - Check voice ID validity
   - Monitor API quota

### Frontend Issues

1. **WebSocket Connection Failed**
   - Ensure backend is running
   - Check CORS configuration
   - Verify port accessibility

2. **Audio Not Working**
   - Grant microphone permissions
   - Check audio device settings

## License

MIT License
