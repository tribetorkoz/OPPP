"""Sync API routes."""

import uuid
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from dee.api.v1.routes.ingest import OrganizationDep, get_current_org
from dee.database import get_db
from dee.exceptions import NotFoundException
from dee.models import Organization, SyncJob

router = APIRouter()


# Pydantic schemas
class SyncJobResponse(BaseModel):
    """Sync job response."""

    id: uuid.UUID
    connector_id: Optional[uuid.UUID]
    status: str
    documents_found: int
    documents_changed: int
    documents_processed: int
    errors: list[dict]
    started_at: str
    completed_at: Optional[str]
    next_run_at: Optional[str]


class SyncStatsResponse(BaseModel):
    """Sync statistics."""

    total_syncs: int
    completed_syncs: int
    failed_syncs: int
    total_documents_synced: int
    average_documents_per_sync: float


@router.get("/jobs", response_model=list[SyncJobResponse])
async def list_sync_jobs(
    org_id: uuid.UUID,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_org),
) -> list[SyncJobResponse]:
    """List sync jobs for an organization."""
    
    result = await db.execute(
        select(SyncJob)
        .where(SyncJob.org_id == org_id)
        .order_by(SyncJob.started_at.desc())
        .limit(limit)
    )
    jobs = result.scalars().all()
    
    return [
        SyncJobResponse(
            id=j.id,
            connector_id=j.connector_id,
            status=j.status,
            documents_found=j.documents_found,
            documents_changed=j.documents_changed,
            documents_processed=j.documents_processed,
            errors=j.errors,
            started_at=j.started_at.isoformat(),
            completed_at=j.completed_at.isoformat() if j.completed_at else None,
            next_run_at=j.next_run_at.isoformat() if j.next_run_at else None,
        )
        for j in jobs
    ]


@router.get("/jobs/{job_id}", response_model=SyncJobResponse)
async def get_sync_job(
    job_id: uuid.UUID,
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_org),
) -> SyncJobResponse:
    """Get a specific sync job."""
    
    result = await db.execute(
        select(SyncJob).where(
            SyncJob.id == job_id,
            SyncJob.org_id == org_id,
        )
    )
    job = result.scalar_one_or_none()
    
    if not job:
        raise NotFoundException("SyncJob", str(job_id))
    
    return SyncJobResponse(
        id=job.id,
        connector_id=job.connector_id,
        status=job.status,
        documents_found=job.documents_found,
        documents_changed=job.documents_changed,
        documents_processed=job.documents_processed,
        errors=job.errors,
        started_at=job.started_at.isoformat(),
        completed_at=job.completed_at.isoformat() if job.completed_at else None,
        next_run_at=job.next_run_at.isoformat() if job.next_run_at else None,
    )


@router.get("/stats", response_model=SyncStatsResponse)
async def get_sync_stats(
    org_id: uuid.UUID,
    days: int = 30,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_org),
) -> SyncStatsResponse:
    """Get sync statistics for an organization."""
    
    since = datetime.utcnow() - timedelta(days=days)
    
    result = await db.execute(
        select(SyncJob).where(
            SyncJob.org_id == org_id,
            SyncJob.started_at >= since,
        )
    )
    jobs = result.scalars().all()
    
    total = len(jobs)
    completed = sum(1 for j in jobs if j.status == "completed")
    failed = sum(1 for j in jobs if j.status == "failed")
    total_docs = sum(j.documents_processed for j in jobs)
    avg_docs = total_docs / total if total > 0 else 0.0
    
    return SyncStatsResponse(
        total_syncs=total,
        completed_syncs=completed,
        failed_syncs=failed,
        total_documents_synced=total_docs,
        average_documents_per_sync=round(avg_docs, 2),
    )


@router.post("/cancel/{job_id}")
async def cancel_sync_job(
    job_id: uuid.UUID,
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_org),
) -> dict:
    """Cancel a running sync job."""
    
    result = await db.execute(
        select(SyncJob).where(
            SyncJob.id == job_id,
            SyncJob.org_id == org_id,
        )
    )
    job = result.scalar_one_or_none()
    
    if not job:
        raise NotFoundException("SyncJob", str(job_id))
    
    if job.status not in ["pending", "running"]:
        raise ValueError(f"Cannot cancel job with status: {job.status}")
    
    # Note: This only marks the job as cancelled in DB
    # The actual Celery task needs to check this flag
    job.status = "cancelled"
    await db.commit()
    
    return {"message": "Sync job cancelled", "job_id": str(job_id)}
