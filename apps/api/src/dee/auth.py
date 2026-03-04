"""Authentication dependencies."""

from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, APIKeyHeader
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from dee.database import get_db
from dee.models import Organization
from dee.security import decode_token, verify_api_key, hash_api_key
from dee.exceptions import UnauthorizedException, ForbiddenException

# API Key header
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

# JWT Bearer token
bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_organization(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    api_key: Optional[str] = Depends(api_key_header),
    db: AsyncSession = Depends(get_db),
) -> Organization:
    """Get current organization from JWT or API key."""
    
    org = None
    
    # Try JWT token first
    if credentials:
        token = credentials.credentials
        payload = decode_token(token)
        
        if payload:
            org_id = payload.get("sub") or payload.get("org_id")
            if org_id:
                result = await db.execute(
                    select(Organization).where(Organization.id == org_id)
                )
                org = result.scalar_one_or_none()
    
    # Try API key
    if not org and api_key:
        api_key_hash = hash_api_key(api_key)
        result = await db.execute(
            select(Organization).where(Organization.api_key_hash == api_key_hash)
        )
        org = result.scalar_one_or_none()
    
    if not org:
        raise UnauthorizedException("Invalid or missing authentication")
    
    return org


async def get_optional_organization(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    api_key: Optional[str] = Depends(api_key_header),
    db: AsyncSession = Depends(get_db),
) -> Optional[Organization]:
    """Get organization if authenticated, otherwise None."""
    
    try:
        return await get_current_organization(credentials, api_key, db)
    except UnauthorizedException:
        return None


def require_plan(plans: list[str]):
    """Dependency to require specific plan."""
    
    async def check_plan(
        org: Organization = Depends(get_current_organization),
    ) -> Organization:
        if org.plan not in plans:
            raise ForbiddenException(
                f"This feature requires {', '.join(plans)} plan"
            )
        return org
    
    return check_plan
