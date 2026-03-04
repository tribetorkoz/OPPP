"""Admin API routes."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from dee.api.v1.routes.ingest import OrganizationDep, get_current_org
from dee.database import get_db
from dee.exceptions import NotFoundException
from dee.models import (
    Chunk,
    Connector,
    Contradiction,
    Document,
    Organization,
    SyncJob,
    UsageEvent,
)

router = APIRouter()


# Pydantic schemas
class OrganizationResponse(BaseModel):
    """Organization response."""

    id: uuid.UUID
    name: str
    plan: str
    created_at: str
    usage_pages_month: int
    usage_api_calls: int


class DashboardStats(BaseModel):
    """Dashboard statistics."""

    total_organizations: int
    total_documents: int
    total_chunks: int
    total_connectors: int
    documents_processed_today: int
    average_processing_time_minutes: float


class UsageMetrics(BaseModel):
    """Usage metrics."""

    org_id: uuid.UUID
    pages_processed: int
    api_calls: int
    storage_gb: float
    period_start: str
    period_end: str


@router.get("/organizations", response_model=list[OrganizationResponse])
async def list_organizations(
    limit: int = 100,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
) -> list[OrganizationResponse]:
    """List all organizations (admin only)."""
    
    result = await db.execute(
        select(Organization)
        .order_by(Organization.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    orgs = result.scalars().all()
    
    return [
        OrganizationResponse(
            id=o.id,
            name=o.name,
            plan=o.plan,
            created_at=o.created_at.isoformat(),
            usage_pages_month=o.usage_pages_month,
            usage_api_calls=o.usage_api_calls,
        )
        for o in orgs
    ]


@router.get("/organizations/{org_id}", response_model=OrganizationResponse)
async def get_organization(
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> OrganizationResponse:
    """Get organization details."""
    
    result = await db.execute(
        select(Organization).where(Organization.id == org_id)
    )
    org = result.scalar_one_or_none()
    
    if not org:
        raise NotFoundException("Organization", str(org_id))
    
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        plan=org.plan,
        created_at=org.created_at.isoformat(),
        usage_pages_month=org.usage_pages_month,
        usage_api_calls=org.usage_api_calls,
    )


@router.get("/stats", response_model=DashboardStats)
async def get_dashboard_stats(
    db: AsyncSession = Depends(get_db),
) -> DashboardStats:
    """Get dashboard statistics."""
    
    # Total organizations
    org_count = await db.scalar(select(func.count(Organization.id)))
    
    # Total documents
    doc_count = await db.scalar(select(func.count(Document.id)))
    
    # Total chunks
    chunk_count = await db.scalar(select(func.count(Chunk.id)))
    
    # Total connectors
    connector_count = await db.scalar(select(func.count(Connector.id)))
    
    # Documents processed today
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    docs_today = await db.scalar(
        select(func.count(Document.id)).where(
            Document.processing_completed_at >= today
        )
    )
    
    # Average processing time
    result = await db.execute(
        select(
            Document.processing_started_at,
            Document.processing_completed_at,
        ).where(
            Document.processing_started_at.isnot(None),
            Document.processing_completed_at.isnot(None),
        ).limit(100)
    )
    processing_times = []
    for start, end in result.all():
        if start and end:
            delta = (end - start).total_seconds() / 60
            processing_times.append(delta)
    
    avg_time = sum(processing_times) / len(processing_times) if processing_times else 0.0
    
    return DashboardStats(
        total_organizations=org_count or 0,
        total_documents=doc_count or 0,
        total_chunks=chunk_count or 0,
        total_connectors=connector_count or 0,
        documents_processed_today=docs_today or 0,
        average_processing_time_minutes=round(avg_time, 2),
    )


@router.get("/contradictions", response_model=list[dict])
async def list_contradictions(
    org_id: uuid.UUID,
    unresolved_only: bool = True,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_org),
) -> list[dict]:
    """List contradictions."""
    
    query = select(Contradiction).where(Contradiction.org_id == org_id)
    
    if unresolved_only:
        query = query.where(Contradiction.resolved == False)
    
    query = query.order_by(Contradiction.detected_at.desc()).limit(limit)
    
    result = await db.execute(query)
    contradictions = result.scalars().all()
    
    return [
        {
            "id": str(c.id),
            "topic": c.topic,
            "description": c.description,
            "resolved": c.resolved,
            "detected_at": c.detected_at.isoformat(),
        }
        for c in contradictions
    ]


@router.post("/contradictions/{contradiction_id}/resolve")
async def resolve_contradiction(
    contradiction_id: uuid.UUID,
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_org),
) -> dict:
    """Mark a contradiction as resolved."""
    
    result = await db.execute(
        select(Contradiction).where(
            Contradiction.id == contradiction_id,
            Contradiction.org_id == org_id,
        )
    )
    contradiction = result.scalar_one_or_none()
    
    if not contradiction:
        raise NotFoundException("Contradiction", str(contradiction_id))
    
    contradiction.resolved = True
    await db.commit()
    
    return {"message": "Contradiction resolved", "id": str(contradiction_id)}
