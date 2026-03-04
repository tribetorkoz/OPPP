"""Sync tasks for connector data sources."""

from datetime import datetime
from typing import Optional

from celery import shared_task
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from structlog import get_logger

from dee.config import get_settings
from dee.models import Connector, Document, SyncJob

logger = get_logger(__name__)
settings = get_settings()

engine = create_async_engine(settings.database_url)
async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@shared_task(bind=True, max_retries=3)
def sync_connector(self, connector_id: str):
    """Sync data from a connector."""
    import asyncio
    
    async def _sync():
        async with async_session_factory() as db:
            # Get connector
            result = await db.execute(
                select(Connector).where(Connector.id == connector_id)
            )
            connector = result.scalar_one_or_none()
            
            if not connector:
                logger.error("Connector not found", connector_id=connector_id)
                return
            
            # Create sync job
            job = SyncJob(
                org_id=connector.org_id,
                connector_id=connector.id,
                status="running",
            )
            db.add(job)
            await db.commit()
            await db.refresh(job)
            
            try:
                # Get documents from connector
                documents = await fetch_connector_documents(connector)
                
                job.documents_found = len(documents)
                await db.commit()
                
                # Process each document
                processed = 0
                for doc_data in documents:
                    # Check if document changed
                    existing = await get_existing_document(db, connector.org_id, doc_data)
                    
                    if existing and not has_changed(existing, doc_data):
                        continue  # Skip unchanged documents
                    
                    # Process new/changed document
                    from dee.tasks.ingest import process_document
                    # Would queue processing here
                    processed += 1
                
                job.documents_processed = processed
                job.documents_changed = processed
                job.status = "completed"
                job.completed_at = datetime.utcnow()
                
                # Update connector
                connector.last_sync_at = datetime.utcnow()
                connector.document_count += processed
                
                await db.commit()
                
                logger.info(
                    "Sync completed",
                    connector_id=connector_id,
                    found=len(documents),
                    processed=processed,
                )
                
            except Exception as e:
                logger.error("Sync failed", connector_id=connector_id, error=str(e))
                job.status = "failed"
                job.errors.append({"error": str(e)})
                job.completed_at = datetime.utcnow()
                await db.commit()
                raise self.retry(exc=e)
    
    asyncio.run(_sync())


async def fetch_connector_documents(connector: Connector) -> list[dict]:
    """Fetch documents from connector based on type."""
    
    connector_type = connector.type
    config = connector.config
    
    if connector_type == "google_drive":
        return await fetch_google_drive(connector)
    elif connector_type == "notion":
        return await fetch_notion(connector)
    elif connector_type == "slack":
        return await fetch_slack(connector)
    elif connector_type == "gmail":
        return await fetch_gmail(connector)
    elif connector_type == "s3":
        return await fetch_s3(connector)
    elif connector_type == "github":
        return await fetch_github(connector)
    else:
        logger.warning("Unsupported connector type", type=connector_type)
        return []


async def fetch_google_drive(connector: Connector) -> list[dict]:
    """Fetch documents from Google Drive."""
    # Placeholder - would use Google Drive API
    # Would need OAuth2 setup and token refresh
    return []


async def fetch_notion(connector: Connector) -> list[dict]:
    """Fetch pages from Notion."""
    # Placeholder - would use Notion API
    return []


async def fetch_slack(connector: Connector) -> list[dict]:
    """Fetch messages from Slack."""
    # Placeholder - would use Slack API
    return []


async def fetch_gmail(connector: Connector) -> list[dict]:
    """Fetch emails from Gmail."""
    # Placeholder - would use Gmail API
    return []


async def fetch_s3(connector: Connector) -> list[dict]:
    """Fetch objects from S3."""
    # Placeholder - would use boto3
    return []


async def fetch_github(connector: Connector) -> list[dict]:
    """Fetch files from GitHub."""
    # Placeholder - would use GitHub API
    return []


async def get_existing_document(
    db: AsyncSession,
    org_id: str,
    doc_data: dict,
) -> Optional[Document]:
    """Check if document already exists."""
    result = await db.execute(
        select(Document).where(
            Document.org_id == org_id,
            Document.original_url == doc_data.get("url"),
        )
    )
    return result.scalar_one_or_none()


def has_changed(existing: Document, new: dict) -> bool:
    """Check if document has changed."""
    import hashlib
    
    existing_hash = existing.content_hash or ""
    new_content = new.get("content", "")
    new_hash = hashlib.sha256(new_content.encode()).hexdigest()
    
    return existing_hash != new_hash


class ChangeDetector:
    """Detect changes in data sources."""
    
    @staticmethod
    def compute_hash(content: str) -> str:
        """Compute SHA256 hash of content."""
        import hashlib
        return hashlib.sha256(content.encode()).hexdigest()
    
    @staticmethod
    async def detect_changes(
        existing_hashes: dict[str, str],
        new_documents: list[dict],
    ) -> tuple[list[dict], list[str]]:
        """
        Compare existing and new document hashes.
        
        Returns: (changed_documents, deleted_urls)
        """
        changed = []
        existing_urls = set(existing_hashes.keys())
        new_urls = set()
        
        for doc in new_documents:
            url = doc.get("url", "")
            new_urls.add(url)
            
            if url in existing_hashes:
                # Check if hash changed
                if existing_hashes[url] != doc.get("content_hash"):
                    changed.append(doc)
            else:
                # New document
                changed.append(doc)
        
        # Find deleted
        deleted = list(existing_urls - new_urls)
        
        return changed, deleted
