"""Connectors API routes."""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from dee.api.v1.routes.ingest import OrganizationDep, get_current_org
from dee.database import get_db
from dee.exceptions import NotFoundException, ValidationException
from dee.models import Connector, Organization

router = APIRouter()


# Pydantic schemas
class ConnectorCreate(BaseModel):
    """Create connector request."""

    type: str  # google_drive, notion, slack, gmail, etc.
    name: str
    config: dict = {}
    credentials: Optional[dict] = None
    sync_frequency: str = "hourly"


class ConnectorResponse(BaseModel):
    """Connector response."""

    id: uuid.UUID
    type: str
    name: str
    is_active: bool
    sync_frequency: str
    last_sync_at: Optional[str]
    document_count: int
    created_at: str


class ConnectorUpdate(BaseModel):
    """Update connector request."""

    name: Optional[str] = None
    is_active: Optional[bool] = None
    sync_frequency: Optional[str] = None
    config: Optional[dict] = None


ALLOWED_CONNECTOR_TYPES = [
    "google_drive",
    "notion",
    "slack",
    "gmail",
    "sharepoint",
    "confluence",
    "github",
    "s3",
    "webhook",
]


@router.get("", response_model=list[ConnectorResponse])
async def list_connectors(
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_org),
) -> list[ConnectorResponse]:
    """List all connectors for an organization."""
    
    result = await db.execute(
        select(Connector).where(Connector.org_id == org_id)
    )
    connectors = result.scalars().all()
    
    return [
        ConnectorResponse(
            id=c.id,
            type=c.type,
            name=c.name,
            is_active=c.is_active,
            sync_frequency=c.sync_frequency,
            last_sync_at=c.last_sync_at.isoformat() if c.last_sync_at else None,
            document_count=c.document_count,
            created_at=c.created_at.isoformat(),
        )
        for c in connectors
    ]


@router.post("", response_model=ConnectorResponse)
async def create_connector(
    request: ConnectorCreate,
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_org),
) -> ConnectorResponse:
    """Create a new connector."""
    
    if request.type not in ALLOWED_CONNECTOR_TYPES:
        raise ValidationException(
            f"Unsupported connector type: {request.type}. Allowed: {ALLOWED_CONNECTOR_TYPES}"
        )
    
    connector = Connector(
        org_id=org_id,
        type=request.type,
        name=request.name,
        config=request.config,
        sync_frequency=request.sync_frequency,
    )
    db.add(connector)
    await db.commit()
    await db.refresh(connector)
    
    return ConnectorResponse(
        id=connector.id,
        type=connector.type,
        name=connector.name,
        is_active=connector.is_active,
        sync_frequency=connector.sync_frequency,
        last_sync_at=connector.last_sync_at.isoformat() if connector.last_sync_at else None,
        document_count=connector.document_count,
        created_at=connector.created_at.isoformat(),
    )


@router.get("/{connector_id}", response_model=ConnectorResponse)
async def get_connector(
    connector_id: uuid.UUID,
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_org),
) -> ConnectorResponse:
    """Get a specific connector."""
    
    result = await db.execute(
        select(Connector).where(
            Connector.id == connector_id,
            Connector.org_id == org_id,
        )
    )
    connector = result.scalar_one_or_none()
    
    if not connector:
        raise NotFoundException("Connector", str(connector_id))
    
    return ConnectorResponse(
        id=connector.id,
        type=connector.type,
        name=connector.name,
        is_active=connector.is_active,
        sync_frequency=connector.sync_frequency,
        last_sync_at=connector.last_sync_at.isoformat() if connector.last_sync_at else None,
        document_count=connector.document_count,
        created_at=connector.created_at.isoformat(),
    )


@router.patch("/{connector_id}", response_model=ConnectorResponse)
async def update_connector(
    connector_id: uuid.UUID,
    request: ConnectorUpdate,
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_org),
) -> ConnectorResponse:
    """Update a connector."""
    
    result = await db.execute(
        select(Connector).where(
            Connector.id == connector_id,
            Connector.org_id == org_id,
        )
    )
    connector = result.scalar_one_or_none()
    
    if not connector:
        raise NotFoundException("Connector", str(connector_id))
    
    if request.name is not None:
        connector.name = request.name
    if request.is_active is not None:
        connector.is_active = request.is_active
    if request.sync_frequency is not None:
        connector.sync_frequency = request.sync_frequency
    if request.config is not None:
        connector.config = request.config
    
    await db.commit()
    await db.refresh(connector)
    
    return ConnectorResponse(
        id=connector.id,
        type=connector.type,
        name=connector.name,
        is_active=connector.is_active,
        sync_frequency=connector.sync_frequency,
        last_sync_at=connector.last_sync_at.isoformat() if connector.last_sync_at else None,
        document_count=connector.document_count,
        created_at=connector.created_at.isoformat(),
    )


@router.delete("/{connector_id}")
async def delete_connector(
    connector_id: uuid.UUID,
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_org),
) -> dict:
    """Delete a connector."""
    
    result = await db.execute(
        select(Connector).where(
            Connector.id == connector_id,
            Connector.org_id == org_id,
        )
    )
    connector = result.scalar_one_or_none()
    
    if not connector:
        raise NotFoundException("Connector", str(connector_id))
    
    await db.delete(connector)
    await db.commit()
    
    return {"message": "Connector deleted successfully"}


@router.post("/{connector_id}/sync")
async def trigger_sync(
    connector_id: uuid.UUID,
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_org),
) -> dict:
    """Trigger a manual sync for a connector."""
    
    result = await db.execute(
        select(Connector).where(
            Connector.id == connector_id,
            Connector.org_id == org_id,
        )
    )
    connector = result.scalar_one_or_none()
    
    if not connector:
        raise NotFoundException("Connector", str(connector_id))
    
    # Queue sync task
    from dee.tasks.sync import sync_connector
    sync_connector.delay(str(connector_id))
    
    return {"message": "Sync triggered", "connector_id": str(connector_id)}
