"""Document ingestion tasks."""

import hashlib
import os
import tempfile
from datetime import datetime
from pathlib import Path

from celery import shared_task
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from structlog import get_logger

from dee.config import get_settings

logger = get_logger(__name__)
settings = get_settings()

# Create async engine for tasks
engine = create_async_engine(settings.database_url)
async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db_session():
    """Get database session."""
    async with async_session_factory() as session:
        yield session


@shared_task(bind=True, max_retries=3)
def process_document(self, document_id: str, file_path: str, file_ext: str):
    """Process a document through the entire pipeline."""
    import asyncio
    
    async def _process():
        from dee.models import Document, Organization
        from dee.tasks.parsers import get_parser
        from dee.tasks.chunkers import semantic_chunker
        from dee.tasks.embedders import embed_chunks
        from dee.tasks.indexers import index_chunks_to_qdrant, index_entities_to_neo4j
        from dee.services.llm import classify_content_type
        
        async with async_session_factory() as db:
            # Get document
            result = await db.execute(
                select(Document).where(Document.id == document_id)
            )
            doc = result.scalar_one_or_none()
            
            if not doc:
                logger.error("Document not found", document_id=document_id)
                return
            
            try:
                # Update status to parsing
                doc.processing_status = "parsing"
                doc.processing_started_at = datetime.utcnow()
                await db.commit()
                
                # Parse document
                parser = get_parser(file_ext)
                parsed = parser.parse(file_path)
                
                doc.page_count = parsed.get("page_count", 0)
                doc.language = parsed.get("language", "en")
                doc.metadata = parsed.get("metadata", {})
                
                # Compute content hash
                content_hash = hashlib.sha256(parsed["text"].encode()).hexdigest()
                doc.content_hash = content_hash
                
                await db.commit()
                
                # Update status to enriching
                doc.processing_status = "enriching"
                await db.commit()
                
                # Chunk text
                chunks = await semantic_chunker(
                    text=parsed["text"],
                    doc_id=str(doc.id),
                    metadata={"title": doc.title, "source_type": doc.source_type},
                )
                
                # Enrich chunks with entities and topics
                for chunk in chunks:
                    # Classify content type for temporal decay
                    classification = await classify_content_type(chunk["text"])
                    chunk["content_type"] = classification["content_type"]
                    chunk["importance_score"] = classification.get("confidence", 0.5)
                    
                    # Extract entities (simplified - would use NER in production)
                    chunk["entities"] = []  # Would use spaCy or LLM for extraction
                    chunk["topics"] = []  # Would use LLM for topic extraction
                
                # Update status to indexing
                doc.processing_status = "indexing"
                doc.chunk_count = len(chunks)
                await db.commit()
                
                # Generate embeddings and index
                chunks_with_embeddings = await embed_chunks(chunks)
                
                await index_chunks_to_qdrant(
                    org_id=str(doc.org_id),
                    chunks=chunks_with_embeddings,
                )
                
                # Index to Neo4j graph
                all_entities = []
                for chunk in chunks_with_embeddings:
                    all_entities.extend(chunk.get("entities", []))
                
                if all_entities:
                    await index_entities_to_neo4j(
                        org_id=str(doc.org_id),
                        doc_id=str(doc.id),
                        entities=all_entities,
                    )
                
                # Mark as complete
                doc.processing_status = "done"
                doc.processing_completed_at = datetime.utcnow()
                await db.commit()
                
                logger.info(
                    "Document processed successfully",
                    document_id=document_id,
                    chunk_count=len(chunks),
                )
                
            except Exception as e:
                logger.error(
                    "Document processing failed",
                    document_id=document_id,
                    error=str(e),
                )
                doc.processing_status = "error"
                doc.error_message = str(e)
                await db.commit()
                raise self.retry(exc=e)
            
            finally:
                # Cleanup temp file
                if os.path.exists(file_path):
                    os.remove(file_path)
    
    # Run async function
    asyncio.run(_process())
