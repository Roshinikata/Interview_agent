"""Scoring engine for interview evaluation."""

import json
import re
from typing import Dict, List, Optional

import boto3

from config import interview_config
from models import (
    FinalEvaluation,
    InterviewSession,
    QuestionResponse,
    RoundScore,
)


class ScoringEngine:
    """Handles all scoring and evaluation logic."""

    def __init__(self):
        """Initialize the scoring engine."""
        self.bedrock_client = boto3.client(
            "bedrock-runtime",
            region_name=interview_config.AWS_REGION,
            aws_access_key_id=interview_config.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=interview_config.AWS_SECRET_ACCESS_KEY
        )

    async def score_response(
        self,
        question: str,
        response: str,
        round_id: str,
        context: str = ""
    ) -> QuestionResponse:
        """Score a single question-response pair."""
        scoring_prompt = f"""You are evaluating a VLSI technical interview response.

Round: {round_id}
Question: {question}
Candidate Response: {response}

Additional Context: {context}

Evaluate and return ONLY a JSON object:
{{
    "technical_score": 0-10,
    "communication_score": 0-10,
    "feedback": "Brief internal note about the response quality",
    "strengths": ["point1"],
    "weaknesses": ["point1"]
}}

Scoring criteria:
- Technical Score (0-10): Accuracy, depth, relevance
- Communication Score (0-10): Clarity, structure, confidence

Return only the JSON."""

        try:
            llm_response = self.bedrock_client.invoke_model(
                modelId=interview_config.BEDROCK_MODEL_ID,
                body=json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 300,
                    "messages": [
                        {"role": "user", "content": scoring_prompt}
                    ]
                })
            )

            response_body = json.loads(llm_response["body"].read())
            response_text = response_body["content"][0]["text"]

            json_match = re.search(r'\{[^{}]*\}', response_text, re.DOTALL)
            if json_match:
                scores = json.loads(json_match.group())
                technical = scores.get("technical_score", 5)
                communication = scores.get("communication_score", 5)

                return QuestionResponse(
                    question=question,
                    response=response,
                    score=(technical * 0.7 + communication * 0.3),
                    feedback=scores.get("feedback", "")
                )

        except Exception as e:
            print(f"Scoring error: {e}")

        # Default scoring on error
        return QuestionResponse(
            question=question,
            response=response,
            score=5.0,
            feedback="Auto-scored due to evaluation error"
        )

    def calculate_round_score(self, qa_pairs: List[QuestionResponse]) -> Dict:
        """Calculate aggregate score for a round."""
        if not qa_pairs:
            return {
                "technical_score": 0,
                "communication_score": 0,
                "total_score": 0
            }

        total_score = sum(qa.score for qa in qa_pairs)
        avg_score = total_score / len(qa_pairs)

        # Normalize to percentage
        normalized_score = (avg_score / 10) * 100

        return {
            "technical_score": normalized_score,
            "communication_score": normalized_score * 0.9,  # Slightly lower
            "total_score": normalized_score,
            "questions_answered": len(qa_pairs)
        }

    def create_round_score(
        self,
        round_id: str,
        round_name: str,
        qa_pairs: List[QuestionResponse]
    ) -> RoundScore:
        """Create a complete round score object."""
        scores = self.calculate_round_score(qa_pairs)

        strengths = []
        weaknesses = []

        for qa in qa_pairs:
            if qa.score >= 7:
                strengths.append(f"Good understanding shown in: {qa.question[:50]}...")
            elif qa.score <= 4:
                weaknesses.append(f"Needs improvement in: {qa.question[:50]}...")

        return RoundScore(
            round_id=round_id,
            round_name=round_name,
            questions_asked=len(qa_pairs),
            questions_answered=len([qa for qa in qa_pairs if qa.response.strip()]),
            technical_score=scores["technical_score"],
            communication_score=scores["communication_score"],
            total_score=scores["total_score"],
            strengths=strengths[:3],
            weaknesses=weaknesses[:3],
            qa_pairs=qa_pairs
        )

    def calculate_weighted_score(
        self,
        round_scores: Dict[str, RoundScore]
    ) -> float:
        """Calculate final weighted score across all rounds."""
        total_weighted = 0
        total_weight = 0

        for round_id, weight in interview_config.ROUND_WEIGHTS.items():
            if round_id in round_scores:
                round_score = round_scores[round_id]
                total_weighted += round_score.total_score * weight
                total_weight += weight

        if total_weight == 0:
            return 0

        return total_weighted / total_weight * 100 / 100  # Normalize

    def calculate_communication_score(
        self,
        round_scores: Dict[str, RoundScore]
    ) -> float:
        """Calculate overall communication score."""
        if not round_scores:
            return 0

        total_comm = sum(rs.communication_score for rs in round_scores.values())
        return total_comm / len(round_scores)

    def aggregate_strengths_weaknesses(
        self,
        round_scores: Dict[str, RoundScore]
    ) -> tuple:
        """Aggregate strengths and weaknesses across rounds."""
        all_strengths = []
        all_weaknesses = []

        for round_score in round_scores.values():
            all_strengths.extend(round_score.strengths)
            all_weaknesses.extend(round_score.weaknesses)

        # Deduplicate and limit
        unique_strengths = list(set(all_strengths))[:5]
        unique_weaknesses = list(set(all_weaknesses))[:5]

        return unique_strengths, unique_weaknesses

    def generate_recommendation(self, weighted_score: float) -> str:
        """Generate hiring recommendation based on score."""
        if weighted_score >= 80:
            return "Strong Hire - Excellent performance across all areas"
        elif weighted_score >= 65:
            return "Hire - Good overall performance with minor gaps"
        elif weighted_score >= 50:
            return "Maybe - Consider for junior role with mentorship"
        elif weighted_score >= 35:
            return "No Hire - Significant gaps in core competencies"
        else:
            return "Strong No Hire - Does not meet minimum requirements"

    async def generate_final_evaluation(
        self,
        session: InterviewSession
    ) -> FinalEvaluation:
        """Generate comprehensive final evaluation."""
        round_scores = session.round_scores

        weighted_score = self.calculate_weighted_score(round_scores)
        communication_score = self.calculate_communication_score(round_scores)
        strengths, weaknesses = self.aggregate_strengths_weaknesses(round_scores)

        # Calculate overall score
        overall_score = (weighted_score * 0.85 + communication_score * 0.15)

        recommendation = self.generate_recommendation(overall_score)

        # Generate summary using LLM
        summary = await self._generate_summary(
            session.candidate_name,
            overall_score,
            strengths,
            weaknesses
        )

        return FinalEvaluation(
            candidate_name=session.candidate_name,
            overall_score=round(overall_score, 1),
            weighted_score=round(weighted_score, 1),
            communication_score=round(communication_score, 1),
            round_breakdown=round_scores,
            strengths=strengths,
            weaknesses=weaknesses,
            recommendation=recommendation,
            summary=summary
        )

    async def _generate_summary(
        self,
        candidate_name: str,
        score: float,
        strengths: List[str],
        weaknesses: List[str]
    ) -> str:
        """Generate a natural language summary."""
        prompt = f"""Generate a brief 2-3 sentence professional summary for this interview:

Candidate: {candidate_name}
Overall Score: {score:.1f}%
Strengths: {', '.join(strengths) if strengths else 'None identified'}
Weaknesses: {', '.join(weaknesses) if weaknesses else 'None identified'}

Write a concise, professional summary. Do not include the score number."""

        try:
            response = self.bedrock_client.invoke_model(
                modelId=interview_config.BEDROCK_MODEL_ID,
                body=json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 150,
                    "messages": [
                        {"role": "user", "content": prompt}
                    ]
                })
            )

            response_body = json.loads(response["body"].read())
            return response_body["content"][0]["text"].strip()

        except Exception as e:
            print(f"Summary generation error: {e}")
            return f"Interview completed for {candidate_name}."

    def get_round_feedback_text(self, round_score: RoundScore) -> str:
        """Generate natural feedback text for round completion."""
        score_level = "excellent" if round_score.total_score >= 80 else \
                      "good" if round_score.total_score >= 60 else \
                      "fair" if round_score.total_score >= 40 else "needs work"

        feedback = f"Alright, that wraps up our {round_score.round_name}. "
        feedback += f"You did {score_level} overall. "

        if round_score.strengths:
            feedback += f"I particularly liked your response about {round_score.strengths[0][:30]}. "

        return feedback


# Global instance
scoring_engine = ScoringEngine()
