"""Query API routes with RAG functionality."""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, SearchParams
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from dee.auth import get_current_organization
from dee.config import get_settings
from dee.database import get_db
from dee.models import Document, Organization
from dee.services.llm import get_llm_response

router = APIRouter()
settings = get_settings()


# Pydantic schemas
class QueryRequest(BaseModel):
    """Query request."""

    question: str
    top_k: int = 5
    filter_source: Optional[str] = None


class SourceReference(BaseModel):
    """Source reference."""

    id: str
    score: float
    text: str
    document_title: Optional[str]
    page_number: Optional[int]


class QueryResponse(BaseModel):
    """Query response."""

    answer: str
    sources: list[SourceReference]
    confidence: float
    freshness_warning: Optional[str] = None


async def get_qdrant_client() -> QdrantClient:
    """Get Qdrant client."""
    return QdrantClient(url=settings.qdrant_url)


@router.post("", response_model=QueryResponse)
async def query_knowledge(
    request: QueryRequest,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_organization),
    qdrant: QdrantClient = Depends(get_qdrant_client),
) -> QueryResponse:
    """Query the knowledge base using RAG."""
    
    from openai import AsyncOpenAI
    
    # Initialize OpenAI client
    openai = AsyncOpenAI(api_key=settings.openai_api_key)
    
    # Embed the question
    embed_response = await openai.embeddings.create(
        model="text-embedding-3-large",
        input=[request.question],
        dimensions=3072,
    )
    query_embedding = embed_response.data[0].embedding
    
    # Search Qdrant - use authenticated org's collection
    collection_name = f"org_{org.id}_documents"
    
    # Build filters
    must_filters = []
    if request.filter_source:
        must_filters.append(
            Filter(**{"must": [{"key": "source_type", "match": {"value": request.filter_source}}]})
        )
    
    search_params = SearchParams(
        hnsw_ef=128,
        exact=False,
    )
    
    try:
        results = await qdrant.search(
            collection_name=collection_name,
            query_vector=query_embedding,
            limit=request.top_k,
            with_payload=True,
            search_params=search_params,
            query_filter=Filter(**{"must": must_filters}) if must_filters else None,
        )
    except Exception:
        # Collection might not exist yet
        return QueryResponse(
            answer="No documents indexed yet. Upload some documents first.",
            sources=[],
            confidence=0.0,
        )
    
    if not results:
        return QueryResponse(
            answer="No relevant information found in the knowledge base.",
            sources=[],
            confidence=0.0,
        )
    
    # Get document titles for sources
    doc_ids = list(set([r.payload.get("doc_id") for r in results if r.payload.get("doc_id")]))
    doc_titles = {}
    if doc_ids:
        result = await db.execute(
            select(Document.id, Document.title).where(Document.id.in_(doc_ids))
        )
        for doc_id, title in result.all():
            doc_titles[str(doc_id)] = title
    
    # Build context from results
    context_parts = []
    for r in results:
        doc_id = r.payload.get("doc_id", "")
        context_parts.append(
            f"[Source: {doc_titles.get(doc_id, 'Unknown')}]{r.payload.get('text', '')[:500]}"
        )
    
    context = "\n\n---\n\n".join(context_parts)
    
    # Generate answer using LLM
    answer = await get_llm_response(
        question=request.question,
        context=context,
        openai_client=openai,
    )
    
    # Check freshness
    freshness_scores = [r.payload.get("freshness_score", 1.0) for r in results]
    avg_freshness = sum(freshness_scores) / len(freshness_scores)
    
    freshness_warning = None
    if avg_freshness < 0.3:
        freshness_warning = "⚠️ Information may be outdated. Consider re-syncing data sources."
    elif avg_freshness < 0.6:
        freshness_warning = "ℹ️ Some information may be stale."
    
    # Build sources
    sources = [
        SourceReference(
            id=r.id,
            score=r.score,
            text=r.payload.get("text", "")[:200],
            document_title=doc_titles.get(r.payload.get("doc_id", "")),
            page_number=r.payload.get("page_number"),
        )
        for r in results
    ]
    
    confidence = results[0].score if results else 0.0
    
    return QueryResponse(
        answer=answer,
        sources=sources,
        confidence=confidence,
        freshness_warning=freshness_warning,
    )


@router.get("/sources")
async def list_sources(
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_organization),
) -> dict:
    """List all document sources."""
    
    result = await db.execute(
        select(Document.source_type)
        .where(Document.org_id == org.id)
        .distinct()
    )
    sources = [row[0] for row in result.all() if row[0]]
    
    return {"sources": sources}
