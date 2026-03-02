"""LangGraph interview workflow implementation."""

import json
import uuid
from typing import Any, Dict, List, Optional, TypedDict

import boto3
from langgraph.graph import END, StateGraph

from config import interview_config, INTERVIEWER_SYSTEM_PROMPT
from models import (
    InterviewSession,
    InterviewState,
    LangGraphState,
    QuestionResponse,
    ResumeData,
    RoundScore,
)
from resume_parser import resume_parser
from scoring_engine import scoring_engine


class InterviewGraphState(TypedDict):
    """State type for LangGraph."""
    session_id: str
    candidate_name: str
    current_state: str
    previous_state: Optional[str]
    resume_data: Optional[Dict]
    current_round_index: int
    current_question_index: int
    rounds_completed: List[str]
    round_scores: Dict[str, Dict]
    conversation_history: List[Dict[str, str]]
    current_message: str
    pending_response: str
    awaiting_input: bool
    is_interrupted: bool
    current_qa_pairs: List[Dict]
    error: Optional[str]
    skip_current_round: bool


class InterviewGraph:
    """LangGraph-based interview workflow."""

    def __init__(self):
        """Initialize the interview graph."""
        self.bedrock_client = boto3.client(
            "bedrock-runtime",
            region_name=interview_config.AWS_REGION,
            aws_access_key_id=interview_config.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=interview_config.AWS_SECRET_ACCESS_KEY
        )
        self.graph = self._build_graph()
        self.sessions: Dict[str, InterviewGraphState] = {}

    def _build_graph(self) -> StateGraph:
        """Build the interview state graph."""
        workflow = StateGraph(InterviewGraphState)

        # Add nodes for each state
        workflow.add_node("greeting", self._greeting_node)
        workflow.add_node("ask_name", self._ask_name_node)
        workflow.add_node("ask_resume", self._ask_resume_node)
        workflow.add_node("resume_validation", self._resume_validation_node)
        workflow.add_node("round_selection", self._round_selection_node)
        workflow.add_node("conduct_round", self._conduct_round_node)
        workflow.add_node("round_feedback", self._round_feedback_node)
        workflow.add_node("next_round", self._next_round_node)
        workflow.add_node("final_evaluation", self._final_evaluation_node)
        workflow.add_node("end_interview", self._end_interview_node)

        # Set entry point
        workflow.set_entry_point("greeting")

        # Add conditional edges
        workflow.add_conditional_edges(
            "greeting",
            self._route_from_greeting,
            {"ask_name": "ask_name", "end": END}
        )

        workflow.add_conditional_edges(
            "ask_name",
            self._route_from_ask_name,
            {"ask_resume": "ask_resume", "wait": END}
        )

        workflow.add_conditional_edges(
            "ask_resume",
            self._route_from_ask_resume,
            {"resume_validation": "resume_validation", "wait": END}
        )

        workflow.add_conditional_edges(
            "resume_validation",
            self._route_from_resume_validation,
            {"round_selection": "round_selection", "ask_resume": "ask_resume", "end": END}
        )

        workflow.add_conditional_edges(
            "round_selection",
            self._route_from_round_selection,
            {"conduct_round": "conduct_round", "wait": END}
        )

        workflow.add_conditional_edges(
            "conduct_round",
            self._route_from_conduct_round,
            {"conduct_round": "conduct_round", "round_feedback": "round_feedback", "wait": END}
        )

        workflow.add_conditional_edges(
            "round_feedback",
            self._route_from_round_feedback,
            {"next_round": "next_round"}
        )

        workflow.add_conditional_edges(
            "next_round",
            self._route_from_next_round,
            {"round_selection": "round_selection", "final_evaluation": "final_evaluation"}
        )

        workflow.add_edge("final_evaluation", "end_interview")
        workflow.add_edge("end_interview", END)

        return workflow.compile()

    def create_session(self) -> str:
        """Create a new interview session."""
        session_id = str(uuid.uuid4())
        self.sessions[session_id] = {
            "session_id": session_id,
            "candidate_name": "",
            "current_state": InterviewState.GREETING.value,
            "previous_state": None,
            "resume_data": None,
            "current_round_index": 0,
            "current_question_index": 0,
            "rounds_completed": [],
            "round_scores": {},
            "conversation_history": [],
            "current_message": "",
            "pending_response": "",
            "awaiting_input": False,
            "is_interrupted": False,
            "current_qa_pairs": [],
            "error": None,
            "skip_current_round": False
        }
        return session_id

    def get_session(self, session_id: str) -> Optional[InterviewGraphState]:
        """Get session by ID."""
        return self.sessions.get(session_id)

    async def process_input(
        self,
        session_id: str,
        user_input: str
    ) -> Dict[str, Any]:
        """Process user input and return response."""
        session = self.sessions.get(session_id)
        if not session:
            return {"error": "Session not found"}

        # Store the user input
        session["current_message"] = user_input
        session["awaiting_input"] = False
        session["is_interrupted"] = False

        # Add to conversation history
        session["conversation_history"].append({
            "role": "user",
            "content": user_input
        })

        # Run the graph
        result = await self._run_graph(session)

        return result

    async def handle_resume_upload(
        self,
        session_id: str,
        content: bytes,
        filename: str
    ) -> Dict[str, Any]:
        """Handle resume upload."""
        session = self.sessions.get(session_id)
        if not session:
            return {"error": "Session not found"}

        try:
            resume_data = await resume_parser.validate_resume(content, filename)
            session["resume_data"] = resume_data.model_dump()
            session["current_state"] = InterviewState.RESUME_VALIDATION.value

            # Process the validation
            return await self._run_graph(session)

        except Exception as e:
            return {
                "error": f"Resume processing failed: {str(e)}",
                "state": session["current_state"]
            }

    async def handle_interrupt(self, session_id: str) -> Dict[str, Any]:
        """Handle user interrupt."""
        session = self.sessions.get(session_id)
        if not session:
            return {"error": "Session not found"}

        session["is_interrupted"] = True
        session["awaiting_input"] = True

        return {
            "text": "I hear you. Go ahead, I'm listening.",
            "state": session["current_state"],
            "interrupted": True
        }

    async def handle_skip_round(self, session_id: str) -> Dict[str, Any]:
        """Handle skip round request."""
        session = self.sessions.get(session_id)
        if not session:
            return {"error": "Session not found"}

        # Only allow skipping during conduct_round state
        if session.get("current_state") != InterviewState.CONDUCT_ROUND.value:
            return {
                "error": "Cannot skip at this stage",
                "state": session["current_state"]
            }

        round_index = session.get("current_round_index", 0)
        if round_index >= len(interview_config.ROUNDS):
            return {"error": "No round to skip"}

        current_round = interview_config.ROUNDS[round_index]

        # Store skipped round with 0 score
        session["round_scores"][current_round["id"]] = {
            "round_id": current_round["id"],
            "round_name": current_round["name"],
            "total_score": 0,
            "questions_asked": 0,
            "qa_pairs": [],
            "skipped": True
        }

        session["rounds_completed"].append(current_round["id"])
        session["current_round_index"] = round_index + 1
        session["current_question_index"] = 0
        session["current_qa_pairs"] = []

        # Check if more rounds exist
        if session["current_round_index"] >= len(interview_config.ROUNDS):
            session["current_state"] = InterviewState.FINAL_EVALUATION.value
            response_text = (
                f"Alright, I've noted that you've skipped {current_round['name']}. "
                "That was our last round, so let me compile your final results."
            )
        else:
            session["current_state"] = InterviewState.ROUND_SELECTION.value
            next_round = interview_config.ROUNDS[session["current_round_index"]]
            response_text = (
                f"No problem, I've skipped {current_round['name']}. "
                f"Let's move on to {next_round['name']}."
            )

        session["pending_response"] = response_text
        session["conversation_history"].append({
            "role": "assistant",
            "content": response_text
        })

        # Continue the flow
        return await self._run_graph(session)

    async def _run_graph(self, session: InterviewGraphState) -> Dict[str, Any]:
        """Execute graph from current state."""
        try:
            # Invoke the compiled graph
            result = self.graph.invoke(session)

            # Update session with result
            self.sessions[session["session_id"]] = result

            return {
                "text": result.get("pending_response", ""),
                "state": result.get("current_state"),
                "awaiting_input": result.get("awaiting_input", False),
                "should_request_resume": result.get("current_state") == InterviewState.ASK_RESUME.value,
                "round_info": self._get_round_info(result),
                "is_complete": result.get("current_state") == InterviewState.END_INTERVIEW.value
            }

        except Exception as e:
            print(f"Graph execution error: {e}")
            return {
                "error": str(e),
                "state": session.get("current_state")
            }

    def _get_round_info(self, session: InterviewGraphState) -> Optional[Dict]:
        """Get current round information."""
        if session.get("current_state") not in [
            InterviewState.CONDUCT_ROUND.value,
            InterviewState.ROUND_FEEDBACK.value
        ]:
            return None

        round_index = session.get("current_round_index", 0)
        if round_index < len(interview_config.ROUNDS):
            current_round = interview_config.ROUNDS[round_index]
            return {
                "round_id": current_round["id"],
                "round_name": current_round["name"],
                "question_number": session.get("current_question_index", 0) + 1,
                "total_questions": current_round["num_questions"],
                "total_rounds": len(interview_config.ROUNDS),
                "current_round_number": round_index + 1
            }
        return None

    async def _call_llm(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str
    ) -> str:
        """Call Bedrock Claude model."""
        try:
            response = self.bedrock_client.invoke_model(
                modelId=interview_config.BEDROCK_MODEL_ID,
                body=json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 300,
                    "system": system_prompt,
                    "messages": messages
                })
            )

            response_body = json.loads(response["body"].read())
            return response_body["content"][0]["text"]

        except Exception as e:
            print(f"LLM call error: {e}")
            return "I apologize, I'm having a moment. Could you repeat that?"

    async def _call_llm_streaming(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str
    ):
        """Stream response from Bedrock Claude."""
        try:
            response = self.bedrock_client.invoke_model_with_response_stream(
                modelId=interview_config.BEDROCK_MODEL_ID,
                body=json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 300,
                    "system": system_prompt,
                    "messages": messages
                })
            )

            for event in response.get("body"):
                chunk = json.loads(event["chunk"]["bytes"])
                if chunk["type"] == "content_block_delta":
                    yield chunk["delta"].get("text", "")

        except Exception as e:
            print(f"Streaming LLM error: {e}")
            yield "I apologize, let me try that again."

    # Node implementations
    def _greeting_node(self, state: InterviewGraphState) -> InterviewGraphState:
        """Handle greeting state."""
        state["pending_response"] = (
            "Hello! Welcome to the VLSI technical interview. "
            "I'm excited to chat with you today and learn about your experience. "
            "Before we dive in, could you tell me your name?"
        )
        state["current_state"] = InterviewState.ASK_NAME.value
        state["awaiting_input"] = True

        state["conversation_history"].append({
            "role": "assistant",
            "content": state["pending_response"]
        })

        return state

    def _ask_name_node(self, state: InterviewGraphState) -> InterviewGraphState:
        """Handle name collection."""
        user_input = state.get("current_message", "").strip()

        if user_input:
            # Extract name from input
            name = self._extract_name(user_input)
            state["candidate_name"] = name

            state["pending_response"] = (
                f"Great to meet you, {name}! "
                "To help me understand your background better, "
                "could you please share your resume? "
                "You can upload it as a PDF or text file."
            )
            state["current_state"] = InterviewState.ASK_RESUME.value
        else:
            state["pending_response"] = "I didn't quite catch that. What's your name?"

        state["awaiting_input"] = True
        state["conversation_history"].append({
            "role": "assistant",
            "content": state["pending_response"]
        })

        return state

    def _extract_name(self, text: str) -> str:
        """Extract name from user input."""
        # Simple extraction - take capitalized words or full response
        words = text.split()
        name_words = []

        for word in words:
            clean_word = word.strip(".,!?")
            if clean_word and (clean_word[0].isupper() or len(name_words) == 0):
                # Skip common non-name words
                if clean_word.lower() not in ["i", "am", "my", "name", "is", "hi", "hello", "i'm"]:
                    name_words.append(clean_word)

        if name_words:
            return " ".join(name_words[:2])  # Max 2 words
        return text.split()[0] if words else "there"

    def _ask_resume_node(self, state: InterviewGraphState) -> InterviewGraphState:
        """Handle resume request."""
        if not state.get("resume_data"):
            state["pending_response"] = (
                "I'm ready whenever you are. "
                "Just upload your resume and we'll get started with the interview."
            )
            state["awaiting_input"] = True
        return state

    def _resume_validation_node(self, state: InterviewGraphState) -> InterviewGraphState:
        """Validate resume for VLSI relevance."""
        resume_data = state.get("resume_data")

        if not resume_data:
            state["pending_response"] = (
                "I don't see a resume yet. Could you please upload it?"
            )
            state["current_state"] = InterviewState.ASK_RESUME.value
            state["awaiting_input"] = True
            return state

        if not resume_data.get("is_vlsi_relevant", False):
            state["pending_response"] = (
                "Thank you for sharing your resume. However, I noticed it doesn't seem to "
                "have much VLSI or semiconductor-related experience. "
                "I'm specialized for VLSI technical interviews. "
                "Would you like to upload a different resume, or should we proceed anyway?"
            )
            state["current_state"] = InterviewState.ASK_RESUME.value
            state["awaiting_input"] = True
            return state

        # Resume is valid
        skills = resume_data.get("key_skills", [])
        skill_text = ", ".join(skills[:3]) if skills else "various areas"

        state["pending_response"] = (
            f"Excellent! I can see you have experience in {skill_text}. "
            "Let me walk you through how this interview will work. "
            "We'll go through five rounds: Aptitude, Core Concepts, Domain Depth, "
            "Tool Knowledge, and finally some Coding scenarios. "
            "Feel free to ask for clarification anytime. Ready to begin?"
        )
        state["current_state"] = InterviewState.ROUND_SELECTION.value
        state["awaiting_input"] = True

        state["conversation_history"].append({
            "role": "assistant",
            "content": state["pending_response"]
        })

        return state

    def _round_selection_node(self, state: InterviewGraphState) -> InterviewGraphState:
        """Select and introduce the next round."""
        round_index = state.get("current_round_index", 0)

        if round_index >= len(interview_config.ROUNDS):
            state["current_state"] = InterviewState.FINAL_EVALUATION.value
            return state

        current_round = interview_config.ROUNDS[round_index]

        state["pending_response"] = (
            f"Alright, let's start with {current_round['name']}. "
            f"{current_round['description']}. "
            "I'll ask you a few questions here. Take your time to think through each one."
        )
        state["current_state"] = InterviewState.CONDUCT_ROUND.value
        state["current_question_index"] = 0
        state["current_qa_pairs"] = []
        state["awaiting_input"] = False

        state["conversation_history"].append({
            "role": "assistant",
            "content": state["pending_response"]
        })

        return state

    def _conduct_round_node(self, state: InterviewGraphState) -> InterviewGraphState:
        """Conduct the current round - ask questions and collect answers."""
        round_index = state.get("current_round_index", 0)
        question_index = state.get("current_question_index", 0)
        current_round = interview_config.ROUNDS[round_index]
        user_input = state.get("current_message", "").strip()

        # If we have user input, it's an answer to previous question
        if user_input and question_index > 0:
            # Score the previous answer
            prev_question = state["current_qa_pairs"][-1]["question"] if state["current_qa_pairs"] else ""
            qa = {
                "question": prev_question,
                "response": user_input,
                "score": 0.0  # Will be scored asynchronously
            }
            if state["current_qa_pairs"]:
                state["current_qa_pairs"][-1]["response"] = user_input

        # Check if round is complete
        if question_index >= current_round["num_questions"]:
            state["current_state"] = InterviewState.ROUND_FEEDBACK.value
            return state

        # Generate next question
        question = self._generate_question(state, current_round, question_index)

        state["pending_response"] = question
        state["current_qa_pairs"].append({
            "question": question,
            "response": "",
            "score": 0.0
        })
        state["current_question_index"] = question_index + 1
        state["awaiting_input"] = True

        state["conversation_history"].append({
            "role": "assistant",
            "content": state["pending_response"]
        })

        return state

    def _generate_question(
        self,
        state: InterviewGraphState,
        round_config: Dict,
        question_index: int
    ) -> str:
        """Generate a question for the current round."""
        # Predefined question banks per round
        question_banks = {
            "aptitude": [
                "Let's start with something fun. If you have a 4-bit counter, how many unique states can it represent?",
                "Here's a quick one: What's the minimum number of NAND gates needed to implement an XOR function?",
                "Think about this: If a flip-flop has a setup time of 2ns and hold time of 1ns, what's the minimum clock period for reliable operation assuming zero propagation delay?",
            ],
            "core_concepts": [
                "Can you explain the difference between a latch and a flip-flop? When would you prefer one over the other?",
                "Walk me through what happens during a setup time violation. How would you fix it?",
                "Tell me about static and dynamic power consumption in CMOS circuits. What are the main contributors to each?",
                "What's metastability and why is it a concern in digital design?",
            ],
            "domain_depth": [
                "How would you handle clock domain crossing in your RTL design? Give me a specific example.",
                "Explain the concept of timing closure. What strategies do you use when you're struggling to meet timing?",
                "Tell me about your experience with low-power design techniques. Which ones have you actually implemented?",
                "What's the difference between synchronous and asynchronous reset, and when would you use each?",
            ],
            "tool_knowledge": [
                "Which EDA tools have you worked with? Walk me through your typical synthesis flow.",
                "How do you use timing constraints in your workflow? Can you give me an example of a tricky constraint you've had to write?",
                "Tell me about your experience with simulation and verification tools. How do you ensure coverage?",
            ],
            "coding_practical": [
                "How would you design a parameterized FIFO in Verilog? What signals would you include?",
                "Write me a simple FSM for a traffic light controller. Just describe the states and transitions.",
                "How would you implement a clock divider that divides by an odd number, say 3, with 50% duty cycle?",
            ]
        }

        round_id = round_config["id"]
        questions = question_banks.get(round_id, [])

        if question_index < len(questions):
            return questions[question_index]

        # Fallback generic question
        return f"Tell me more about your experience with {round_config['topics'][question_index % len(round_config['topics'])]}."

    def _round_feedback_node(self, state: InterviewGraphState) -> InterviewGraphState:
        """Provide feedback after round completion."""
        round_index = state.get("current_round_index", 0)
        current_round = interview_config.ROUNDS[round_index]

        # Calculate round score
        qa_pairs = state.get("current_qa_pairs", [])
        round_score = self._calculate_quick_score(qa_pairs)

        # Store round score
        state["round_scores"][current_round["id"]] = {
            "round_id": current_round["id"],
            "round_name": current_round["name"],
            "total_score": round_score,
            "questions_asked": len(qa_pairs),
            "qa_pairs": qa_pairs
        }

        state["rounds_completed"].append(current_round["id"])

        # Generate feedback
        if round_score >= 70:
            feedback = f"Nice work on {current_round['name']}! You showed solid understanding there."
        elif round_score >= 50:
            feedback = f"Good effort on {current_round['name']}. You covered the basics well."
        else:
            feedback = f"Thanks for working through {current_round['name']}. Let's move on and see how you do in the next section."

        state["pending_response"] = feedback
        state["current_state"] = InterviewState.NEXT_ROUND.value

        state["conversation_history"].append({
            "role": "assistant",
            "content": state["pending_response"]
        })

        return state

    def _calculate_quick_score(self, qa_pairs: List[Dict]) -> float:
        """Quick score calculation based on response length and keywords."""
        if not qa_pairs:
            return 0.0

        total_score = 0
        for qa in qa_pairs:
            response = qa.get("response", "")
            if len(response) > 100:
                total_score += 70
            elif len(response) > 50:
                total_score += 50
            elif len(response) > 20:
                total_score += 30
            else:
                total_score += 10

        return total_score / len(qa_pairs)

    def _next_round_node(self, state: InterviewGraphState) -> InterviewGraphState:
        """Transition to next round or final evaluation."""
        state["current_round_index"] = state.get("current_round_index", 0) + 1

        if state["current_round_index"] >= len(interview_config.ROUNDS):
            state["current_state"] = InterviewState.FINAL_EVALUATION.value
        else:
            state["current_state"] = InterviewState.ROUND_SELECTION.value

        return state

    def _final_evaluation_node(self, state: InterviewGraphState) -> InterviewGraphState:
        """Generate final evaluation."""
        round_scores = state.get("round_scores", {})

        # Calculate weighted score
        total_weighted = 0
        total_weight = 0

        for round_id, weight in interview_config.ROUND_WEIGHTS.items():
            if round_id in round_scores:
                score = round_scores[round_id].get("total_score", 0)
                total_weighted += score * weight
                total_weight += weight

        final_score = total_weighted / total_weight if total_weight > 0 else 0

        # Generate final summary
        candidate_name = state.get("candidate_name", "Candidate")

        if final_score >= 70:
            summary = f"Excellent interview, {candidate_name}! You demonstrated strong technical knowledge across multiple areas."
            recommendation = "Strong consideration for the role"
        elif final_score >= 50:
            summary = f"Good interview, {candidate_name}. You showed solid fundamentals with some areas for growth."
            recommendation = "Consider for the role with development plan"
        else:
            summary = f"Thank you for your time, {candidate_name}. The interview covered a lot of ground."
            recommendation = "May need more experience before this role"

        state["pending_response"] = (
            f"Alright {candidate_name}, that wraps up our technical interview! "
            f"{summary} "
            "I've compiled a detailed score breakdown for you. "
            "Thanks for taking the time to speak with me today. Best of luck!"
        )

        # Store final evaluation
        state["round_scores"]["final"] = {
            "overall_score": final_score,
            "weighted_score": final_score,
            "recommendation": recommendation,
            "summary": summary,
            "round_breakdown": round_scores
        }

        state["current_state"] = InterviewState.END_INTERVIEW.value

        state["conversation_history"].append({
            "role": "assistant",
            "content": state["pending_response"]
        })

        return state

    def _end_interview_node(self, state: InterviewGraphState) -> InterviewGraphState:
        """End the interview."""
        state["awaiting_input"] = False
        return state

    # Routing functions
    def _route_from_greeting(self, state: InterviewGraphState) -> str:
        return "ask_name"

    def _route_from_ask_name(self, state: InterviewGraphState) -> str:
        if state.get("candidate_name"):
            return "ask_resume"
        return "wait"

    def _route_from_ask_resume(self, state: InterviewGraphState) -> str:
        if state.get("resume_data"):
            return "resume_validation"
        return "wait"

    def _route_from_resume_validation(self, state: InterviewGraphState) -> str:
        resume_data = state.get("resume_data")
        if resume_data and resume_data.get("is_vlsi_relevant"):
            return "round_selection"
        if state.get("current_message", "").lower() in ["yes", "proceed", "continue", "okay", "ok"]:
            return "round_selection"
        return "ask_resume"

    def _route_from_round_selection(self, state: InterviewGraphState) -> str:
        if state.get("awaiting_input"):
            return "wait"
        return "conduct_round"

    def _route_from_conduct_round(self, state: InterviewGraphState) -> str:
        if state.get("awaiting_input"):
            return "wait"
        round_index = state.get("current_round_index", 0)
        question_index = state.get("current_question_index", 0)
        current_round = interview_config.ROUNDS[round_index]

        if question_index >= current_round["num_questions"]:
            return "round_feedback"
        return "conduct_round"

    def _route_from_round_feedback(self, state: InterviewGraphState) -> str:
        return "next_round"

    def _route_from_next_round(self, state: InterviewGraphState) -> str:
        if state.get("current_round_index", 0) >= len(interview_config.ROUNDS):
            return "final_evaluation"
        return "round_selection"


# Global instance
interview_graph = InterviewGraph()
