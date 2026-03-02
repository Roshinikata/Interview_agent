"""Resume parsing and validation for VLSI relevance."""

import io
import json
import re
from typing import Optional, Tuple

import boto3
from pypdf import PdfReader

from config import VLSI_KEYWORDS, RESUME_ANALYSIS_PROMPT, interview_config
from models import ResumeData


class ResumeParser:
    """Handles resume parsing and VLSI relevance detection."""

    def __init__(self):
        """Initialize the resume parser with Bedrock client."""
        self.bedrock_client = boto3.client(
            "bedrock-runtime",
            region_name=interview_config.AWS_REGION,
            aws_access_key_id=interview_config.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=interview_config.AWS_SECRET_ACCESS_KEY
        )

    def extract_text_from_pdf(self, pdf_content: bytes) -> str:
        """Extract text from PDF file."""
        try:
            pdf_file = io.BytesIO(pdf_content)
            reader = PdfReader(pdf_file)
            text_parts = []

            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)

            return "\n".join(text_parts)
        except Exception as e:
            raise ValueError(f"Failed to parse PDF: {str(e)}")

    def extract_text_from_txt(self, txt_content: bytes) -> str:
        """Extract text from TXT file."""
        try:
            return txt_content.decode("utf-8")
        except UnicodeDecodeError:
            try:
                return txt_content.decode("latin-1")
            except Exception as e:
                raise ValueError(f"Failed to parse TXT file: {str(e)}")

    def parse_resume(self, content: bytes, filename: str) -> str:
        """Parse resume content based on file type."""
        filename_lower = filename.lower()

        if filename_lower.endswith(".pdf"):
            return self.extract_text_from_pdf(content)
        elif filename_lower.endswith(".txt"):
            return self.extract_text_from_txt(content)
        else:
            raise ValueError(f"Unsupported file format: {filename}")

    def quick_vlsi_check(self, text: str) -> Tuple[bool, float]:
        """Quick keyword-based VLSI relevance check."""
        text_lower = text.lower()
        found_keywords = []

        for keyword in VLSI_KEYWORDS:
            if keyword.lower() in text_lower:
                found_keywords.append(keyword)

        relevance_score = min(100, len(found_keywords) * 5)
        is_relevant = len(found_keywords) >= 3

        return is_relevant, relevance_score

    async def analyze_with_llm(self, resume_text: str) -> dict:
        """Use Claude to analyze resume for VLSI relevance."""
        try:
            prompt = RESUME_ANALYSIS_PROMPT.format(resume_text=resume_text[:4000])

            response = self.bedrock_client.invoke_model(
                modelId=interview_config.BEDROCK_MODEL_ID,
                body=json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 500,
                    "messages": [
                        {"role": "user", "content": prompt}
                    ]
                })
            )

            response_body = json.loads(response["body"].read())
            response_text = response_body["content"][0]["text"]

            # Extract JSON from response
            json_match = re.search(r'\{[^{}]*\}', response_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())

            return {
                "is_vlsi_relevant": False,
                "relevance_score": 0,
                "key_skills": [],
                "experience_level": "unknown",
                "summary": "Could not analyze resume"
            }

        except Exception as e:
            print(f"LLM analysis error: {e}")
            return None

    async def validate_resume(self, content: bytes, filename: str) -> ResumeData:
        """Complete resume validation pipeline."""
        # Extract text
        raw_text = self.parse_resume(content, filename)

        if not raw_text or len(raw_text.strip()) < 50:
            return ResumeData(
                raw_text="",
                is_vlsi_relevant=False,
                relevance_score=0,
                summary="Resume appears to be empty or too short"
            )

        # Quick keyword check
        quick_relevant, quick_score = self.quick_vlsi_check(raw_text)

        # LLM analysis for detailed assessment
        llm_analysis = await self.analyze_with_llm(raw_text)

        if llm_analysis:
            return ResumeData(
                raw_text=raw_text,
                is_vlsi_relevant=llm_analysis.get("is_vlsi_relevant", quick_relevant),
                relevance_score=llm_analysis.get("relevance_score", quick_score),
                key_skills=llm_analysis.get("key_skills", []),
                experience_level=llm_analysis.get("experience_level", "unknown"),
                summary=llm_analysis.get("summary", "")
            )

        # Fallback to quick check results
        return ResumeData(
            raw_text=raw_text,
            is_vlsi_relevant=quick_relevant,
            relevance_score=quick_score,
            summary="Basic keyword analysis performed"
        )

    def get_resume_context(self, resume_data: ResumeData) -> str:
        """Generate context string for interview prompts."""
        if not resume_data or not resume_data.is_vlsi_relevant:
            return "No relevant resume data available."

        context_parts = [
            f"Experience Level: {resume_data.experience_level}",
            f"Key Skills: {', '.join(resume_data.key_skills[:10])}",
            f"Summary: {resume_data.summary}"
        ]

        return "\n".join(context_parts)


# Global instance
resume_parser = ResumeParser()
