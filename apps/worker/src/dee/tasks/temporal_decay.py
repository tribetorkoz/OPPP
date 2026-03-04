"""Temporal Knowledge Decay Engine.

Calculates freshness scores for document chunks based on content type
and time since creation.
"""

from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum
from typing import Optional

import instructor
from openai import AsyncOpenAI
from pydantic import BaseModel

from dee.config import get_settings

settings = get_settings()


class ContentType(str, Enum):
    """Content types with different decay rates."""
    MARKET_DATA = "market_data"
    FINANCIAL_DATA = "financial_data"
    NEWS = "news"
    LEGAL_REGULATION = "legal_regulation"
    TECHNICAL_DOCS = "technical_docs"
    HR_POLICY = "hr_policy"
    HISTORICAL_FACT = "historical_fact"
    GENERAL = "general"


# Half-life in days for each content type
HALF_LIFE_DAYS = {
    ContentType.MARKET_DATA: 1,
    ContentType.FINANCIAL_DATA: 7,
    ContentType.NEWS: 3,
    ContentType.LEGAL_REGULATION: 90,
    ContentType.TECHNICAL_DOCS: 180,
    ContentType.HR_POLICY: 365,
    ContentType.HISTORICAL_FACT: 3650,
    ContentType.GENERAL: 30,
}


class ContentClassification(BaseModel):
    """Content type classification result."""
    content_type: ContentType
    confidence: float
    reasoning: str


@dataclass
class FreshnessResult:
    """Freshness score calculation result."""
    freshness_score: float
    age_days: int
    content_type: ContentType
    stale_warning: bool
    reindex_suggested: bool
    human_readable: str


class TemporalDecayEngine:
    """
    Calculate temporal decay for knowledge chunks.
    
    Uses exponential decay based on content type:
    freshness = importance * 0.5^(age / half_life)
    """
    
    def __init__(self):
        self.client = instructor.from_openai(AsyncOpenAI())
    
    async def classify_content(self, text: str) -> ContentClassification:
        """Classify content type using LLM."""
        return await self.client.chat.completions.create(
            model="gpt-4o-mini",
            response_model=ContentClassification,
            messages=[
                {
                    "role": "user",
                    "content": f"""Classify the following text into one of these content types:
{', '.join([e.value for e in ContentType])}

Text (first 500 chars): {text[:500]}""",
                }
            ],
        )
    
    async def compute_freshness(
        self,
        chunk_text: str,
        created_at: datetime,
        importance_score: float = 0.5,
    ) -> FreshnessResult:
        """Compute freshness score for a chunk."""
        
        # Classify content type
        try:
            classification = await self.classify_content(chunk_text)
            content_type = classification.content_type
        except Exception:
            # Fallback to general
            content_type = ContentType.GENERAL
        
        # Calculate age
        age_days = (datetime.utcnow() - created_at).days
        
        # Get half-life for content type
        half_life = HALF_LIFE_DAYS[content_type]
        
        # Exponential decay: score = importance * 0.5^(age/half_life)
        freshness = importance_score * (0.5 ** (age_days / half_life))
        freshness = max(0.0, min(1.0, freshness))  # Clamp to [0, 1]
        
        # Determine warnings
        stale_warning = freshness < 0.3
        reindex_suggested = freshness < 0.15
        
        return FreshnessResult(
            freshness_score=round(freshness, 4),
            age_days=age_days,
            content_type=content_type,
            stale_warning=stale_warning,
            reindex_suggested=reindex_suggested,
            human_readable=self._humanize(freshness, age_days, content_type),
        )
    
    def _humanize(self, score: float, age: int, ctype: ContentType) -> str:
        """Create human-readable freshness description."""
        if score > 0.8:
            return f"✅ Fresh ({age}d old)"
        elif score > 0.5:
            return f"🟡 Aging ({age}d old) — consider re-syncing"
        elif score > 0.3:
            return f"🟠 Stale ({age}d old) — likely outdated"
        else:
            return f"🔴 Expired ({age}d old) — do not trust without verification"


async def check_freshness(topic: str, chunks: list[dict]) -> dict:
    """Check freshness of information about a topic."""
    
    if not chunks:
        return {
            "topic": topic,
            "fresh": True,
            "message": "No indexed content found for this topic.",
        }
    
    engine = TemporalDecayEngine()
    
    # Get average freshness
    freshness_scores = []
    for chunk in chunks:
        created_at = chunk.get("created_at")
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        
        if created_at:
            result = await engine.compute_freshness(
                chunk_text=chunk.get("text", ""),
                created_at=created_at,
                importance_score=chunk.get("importance_score", 0.5),
            )
            freshness_scores.append(result.freshness_score)
    
    if not freshness_scores:
        return {"topic": topic, "fresh": True, "message": "Unable to determine freshness."}
    
    avg_freshness = sum(freshness_scores) / len(freshness_scores)
    
    if avg_freshness < 0.3:
        return {
            "topic": topic,
            "fresh": False,
            "message": "Information is outdated. Consider re-syncing data sources.",
            "avg_freshness": avg_freshness,
        }
    elif avg_freshness < 0.6:
        return {
            "topic": topic,
            "fresh": True,
            "message": "Some information may be stale.",
            "avg_freshness": avg_freshness,
        }
    else:
        return {
            "topic": topic,
            "fresh": True,
            "message": "Information is up to date.",
            "avg_freshness": avg_freshness,
        }
