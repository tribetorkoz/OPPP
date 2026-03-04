"""Ingestion API routes."""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from dee.auth import get_current_organization
from dee.database import get_db
from dee.exceptions import NotFoundException, ValidationException
from dee.models import Document, Organization

router = APIRouter()


# Pydantic schemas
class IngestResponse(BaseModel):
    """Response for document ingestion."""

    document_id: uuid.UUID
    status: str
    message: str


class DocumentStatusResponse(BaseModel):
    """Document processing status."""

    document_id: uuid.UUID
    title: str | None
    status: str
    processing_status: str
    chunk_count: int
    entity_count: int
    error_message: str | None
    created_at: str
    processing_completed_at: str | None


@router.post("", response_model=IngestResponse)
async def ingest_document(
    file: UploadFile = File(...),
    source_type: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_organization),
) -> IngestResponse:
    """Ingest a document for processing."""
    
    # Validate file
    if not file.filename:
        raise ValidationException("File must have a filename")
    
    # Validate source type
    allowed_types = ["pdf", "email", "docx", "xlsx", "html", "txt", "md"]
    file_ext = file.filename.split(".")[-1].lower()
    if file_ext not in allowed_types:
        raise ValidationException(
            f"Unsupported file type: {file_ext}. Allowed: {allowed_types}"
        )
    
    # Create document record
    document = Document(
        org_id=org.id,
        title=file.filename,
        source_type=source_type or file_ext,
        processing_status="pending",
    )
    db.add(document)
    await db.commit()
    await db.refresh(document)
    
    # Save file to temporary location
    import tempfile
    import os
    
    with tempfile.NamedTemporaryFile(
        delete=False, suffix=f".{file_ext}"
    ) as tmp_file:
        content = await file.read()
        tmp_file.write(content)
        tmp_path = tmp_file.name
    
    # Queue processing task
    from dee.tasks.ingest import process_document
    process_document.delay(str(document.id), tmp_path, file_ext)
    
    return IngestResponse(
        document_id=document.id,
        status="queued",
        message="Document queued for processing",
    )


@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
async def get_document_status(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_organization),
) -> DocumentStatusResponse:
    """Get document processing status."""
    
    from sqlalchemy import select
    
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.org_id == org.id  # Ensure org owns the document
        )
    )
    doc = result.scalar_one_or_none()
    
    if not doc:
        raise NotFoundException("Document", str(document_id))
    
    return DocumentStatusResponse(
        document_id=doc.id,
        title=doc.title,
        status=doc.processing_status,
        processing_status=doc.processing_status,
        chunk_count=doc.chunk_count,
        entity_count=doc.entity_count,
        error_message=doc.error_message,
        created_at=doc.created_at.isoformat(),
        processing_completed_at=doc.processing_completed_at.isoformat() if doc.processing_completed_at else None,
    )


@router.delete("/{document_id}")
async def delete_document(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_organization),
) -> dict:
    """Delete a document and its chunks."""
    
    from sqlalchemy import select
    
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.org_id == org.id  # Ensure org owns the document
        )
    )
    doc = result.scalar_one_or_none()
    
    if not doc:
        raise NotFoundException("Document", str(document_id))
    
    await db.delete(doc)
    await db.commit()
    
    return {"message": "Document deleted successfully"}


@router.get("")
async def list_documents(
    limit: int = 100,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_organization),
) -> dict:
    """List documents for the organization."""
    
    from sqlalchemy import select, func
    
    # Get total count
    count_result = await db.execute(
        select(func.count(Document.id)).where(Document.org_id == org.id)
    )
    total = count_result.scalar() or 0
    
    # Get documents
    result = await db.execute(
        select(Document)
        .where(Document.org_id == org.id)
        .order_by(Document.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    docs = result.scalars().all()
    
    return {
        "documents": [
            {
                "id": str(d.id),
                "title": d.title,
                "source_type": d.source_type,
                "status": d.processing_status,
                "chunk_count": d.chunk_count,
                "created_at": d.created_at.isoformat(),
            }
            for d in docs
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }
