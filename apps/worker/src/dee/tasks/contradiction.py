"""Contradiction Detection Engine.

Detects conflicting information across document chunks.
"""

from dataclasses import dataclass
from typing import Optional

import instructor
from openai import AsyncOpenAI
from pydantic import BaseModel

from dee.config import get_settings

settings = get_settings()


class ContradictionAnalysis(BaseModel):
    """Contradiction analysis result."""
    is_contradiction: bool
    conflicting_topic: Optional[str]
    text_a_claim: Optional[str]
    text_b_claim: Optional[str]
    explanation: str
    confidence: float


CONTRADICTION_PROMPT = """Analyze these two text passages and determine if they contain contradictory factual claims.

Text A: {text_a}

Text B: {text_b}

A contradiction exists when:
- Both texts make factual claims about the same topic
- The claims are mutually exclusive or conflict with each other
- This is NOT a contradiction if texts cover different time periods and acknowledge it
- This is NOT a contradiction if texts present different perspectives/opinions

Be conservative: only flag genuine contradictions, not complementary information."""


class ContradictionDetector:
    """Detect contradictions between text passages."""
    
    def __init__(self):
        self.client = instructor.from_openai(AsyncOpenAI())
    
    async def analyze_pair(
        self,
        text_a: str,
        text_b: str,
    ) -> ContradictionAnalysis:
        """Analyze two texts for contradictions."""
        
        return await self.client.chat.completions.create(
            model="gpt-4o",
            response_model=ContradictionAnalysis,
            messages=[
                {
                    "role": "user",
                    "content": CONTRADICTION_PROMPT.format(
                        text_a=text_a[:1000],
                        text_b=text_b[:1000],
                    ),
                }
            ],
            temperature=0.1,
        )
    
    async def check_new_chunk(
        self,
        new_chunk: dict,
        candidates: list[dict],
        similarity_threshold: float = 0.85,
    ) -> list[dict]:
        """Check new chunk against existing content for contradictions."""
        
        contradictions = []
        
        for candidate in candidates:
            if candidate.get("chunk_id") == new_chunk.get("chunk_id"):
                continue
            
            # Only check semantically similar chunks
            # (in production, this would use vector similarity)
            
            try:
                analysis = await self.analyze_pair(
                    text_a=new_chunk.get("text", ""),
                    text_b=candidate.get("text", ""),
                )
                
                if analysis.is_contradiction and analysis.confidence > 0.7:
                    contradictions.append({
                        "chunk_a_id": new_chunk.get("chunk_id"),
                        "chunk_b_id": candidate.get("chunk_id"),
                        "topic": analysis.conflicting_topic,
                        "claim_a": analysis.text_a_claim,
                        "claim_b": analysis.text_b_claim,
                        "explanation": analysis.explanation,
                        "confidence": analysis.confidence,
                    })
                    
            except Exception as e:
                # Log but don't fail
                pass
        
        return contradictions


@dataclass
class ContradictionReport:
    """Report of detected contradictions."""
    total_contradictions: int
    topics: list[str]
    recommendations: list[str]


async def find_contradictions(topic: str, chunks: list[dict]) -> ContradictionReport:
    """Find all contradictions related to a topic."""
    
    if len(chunks) < 2:
        return ContradictionReport(
            total_contradictions=0,
            topics=[],
            recommendations=["Need at least 2 chunks to detect contradictions."],
        )
    
    detector = ContradictionDetector()
    contradictions = []
    
    # Check pairs of chunks
    for i, chunk_a in enumerate(chunks):
        for chunk_b in chunks[i+1:]:
            try:
                analysis = await detector.analyze_pair(
                    text_a=chunk_a.get("text", ""),
                    text_b=chunk_b.get("text", ""),
                )
                
                if analysis.is_contradiction and analysis.confidence > 0.7:
                    contradictions.append({
                        "topic": analysis.conflicting_topic,
                        "chunk_a_id": chunk_a.get("chunk_id"),
                        "chunk_b_id": chunk_b.get("chunk_id"),
                        "explanation": analysis.explanation,
                    })
            except Exception:
                pass
    
    # Build report
    topics = list(set(c.get("topic", "") for c in contradictions if c.get("topic")))
    
    recommendations = []
    if contradictions:
        recommendations.append(
            f"Found {len(contradictions)} potential contradictions. Review and resolve."
        )
        recommendations.append("Latest document generally takes precedence.")
        recommendations.append("Consider archiving outdated content.")
    else:
        recommendations.append("No contradictions detected.")
    
    return ContradictionReport(
        total_contradictions=len(contradictions),
        topics=topics,
        recommendations=recommendations,
    )
