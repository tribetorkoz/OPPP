"""LLM Service for generating responses."""

import os
from typing import Optional

from openai import AsyncOpenAI


SYSTEM_PROMPT = """You are a precise knowledge assistant for the Data Entropy Engine (DEE).

Your responsibilities:
1. Answer ONLY based on the provided context
2. If the answer is not in the context, say so clearly
3. Always cite your sources by mentioning the document title
4. Be concise but comprehensive
5. If information might be outdated, mention that

Context:
{context}

Question: {question}

Provide a clear, accurate answer with inline citations."""


async def get_llm_response(
    question: str,
    context: str,
    openai_client: Optional[AsyncOpenAI] = None,
    model: str = "gpt-4o",
) -> str:
    """Generate LLM response with context."""
    
    if openai_client is None:
        openai_client = AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
    
    response = await openai_client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT.format(context=context, question=question),
            },
            {"role": "user", "content": question},
        ],
        temperature=0.1,
        max_tokens=2000,
    )
    
    return response.choices[0].message.content


async def classify_content_type(text: str, openai_client: Optional[AsyncOpenAI] = None) -> dict:
    """Classify content type for temporal decay calculation."""
    
    if openai_client is None:
        openai_client = AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
    
    import instructor
    from pydantic import BaseModel
    from enum import Enum
    
    class ContentType(str, Enum):
        MARKET_DATA = "market_data"
        FINANCIAL_DATA = "financial_data"
        NEWS = "news"
        LEGAL_REGULATION = "legal_regulation"
        TECHNICAL_DOCS = "technical_docs"
        HR_POLICY = "hr_policy"
        HISTORICAL_FACT = "historical_fact"
        GENERAL = "general"
    
    class ContentClassification(BaseModel):
        content_type: ContentType
        confidence: float
        reasoning: str
    
    client = instructor.from_openai(openai_client)
    
    result = await client.chat.completions.create(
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
    
    return {
        "content_type": result.content_type.value,
        "confidence": result.confidence,
        "reasoning": result.reasoning,
    }


async def detect_contradiction(
    text_a: str,
    text_b: str,
    openai_client: Optional[AsyncOpenAI] = None,
) -> dict:
    """Detect contradictions between two text passages."""
    
    if openai_client is None:
        openai_client = AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
    
    import instructor
    from pydantic import BaseModel
    
    class ContradictionAnalysis(BaseModel):
        is_contradiction: bool
        conflicting_topic: str | None
        text_a_claim: str | None
        text_b_claim: str | None
        explanation: str
        confidence: float
    
    PROMPT = f"""Analyze these two text passages and determine if they contain contradictory factual claims.

Text A: {text_a[:1000]}
Text B: {text_b[:1000]}

A contradiction exists when:
- Both texts make factual claims about the same topic
- The claims are mutually exclusive or conflict with each other
- This is NOT a contradiction if texts cover different time periods and acknowledge it

Be conservative: only flag genuine contradictions, not complementary information."""
    
    client = instructor.from_openai(openai_client)
    
    result = await client.chat.completions.create(
        model="gpt-4o",
        response_model=ContradictionAnalysis,
        messages=[{"role": "user", "content": PROMPT}],
        temperature=0.1,
    )
    
    return {
        "is_contradiction": result.is_contradiction,
        "conflicting_topic": result.conflicting_topic,
        "text_a_claim": result.text_a_claim,
        "text_b_claim": result.text_b_claim,
        "explanation": result.explanation,
        "confidence": result.confidence,
    }
