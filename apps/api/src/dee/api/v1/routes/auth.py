"""Authentication API routes."""

import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel, EmailStr
from sqlalchemy.ext.asyncio import AsyncSession

from dee.database import get_db
from dee.models import Organization
from dee.security import (
    create_access_token,
    generate_api_key,
    get_password_hash,
    hash_api_key,
    verify_password,
)
from dee.auth import get_current_organization
from dee.config import get_settings

router = APIRouter()
settings = get_settings()


# Pydantic schemas
class OrganizationCreate(BaseModel):
    """Create organization request."""
    name: str
    email: EmailStr
    password: str
    plan: str = "free"


class OrganizationLogin(BaseModel):
    """Login request."""
    email: EmailStr
    password: str


class OrganizationResponse(BaseModel):
    """Organization response."""
    id: uuid.UUID
    name: str
    email: str
    plan: str
    created_at: str


class TokenResponse(BaseModel):
    """Token response."""
    access_token: str
    token_type: str
    expires_in: int


class APIKeyResponse(BaseModel):
    """API key response."""
    api_key: str
    created_at: str


class UpdatePlanRequest(BaseModel):
    """Update plan request."""
    plan: str


@router.post("/register", response_model=OrganizationResponse)
async def register(
    request: OrganizationCreate,
    db: AsyncSession = Depends(get_db),
) -> OrganizationResponse:
    """Register a new organization."""
    from sqlalchemy import select
    
    # Check if email exists
    result = await db.execute(
        select(Organization).where(Organization.name == request.name)
    )
    if result.scalar_one_or_none():
        from dee.exceptions import ValidationException
        raise ValidationException("Organization name already exists")
    
    # Create organization
    org = Organization(
        name=request.name,
        plan=request.plan,
        settings={
            "email": request.email,
            "password_hash": get_password_hash(request.password),
        },
    )
    db.add(org)
    await db.commit()
    await db.refresh(org)
    
    # Generate initial API key
    api_key = generate_api_key()
    org.api_key_hash = hash_api_key(api_key)
    await db.commit()
    
    logger = structlog.get_logger(__name__)
    logger.info("Organization registered", org_id=str(org.id), name=org.name)
    
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        email=request.email,
        plan=org.plan,
        created_at=org.created_at.isoformat(),
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    request: OrganizationLogin,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Login and get access token."""
    from sqlalchemy import select
    
    # Find organization by name (using name as identifier)
    result = await db.execute(
        select(Organization).where(Organization.name == request.email)
    )
    org = result.scalar_one_or_none()
    
    if not org:
        from dee.exceptions import UnauthorizedException
        raise UnauthorizedException("Invalid credentials")
    
    # Verify password
    stored_hash = org.settings.get("password_hash", "")
    if not verify_password(request.password, stored_hash):
        from dee.exceptions import UnauthorizedException
        raise UnauthorizedException("Invalid credentials")
    
    # Create token
    access_token = create_access_token(
        data={"sub": str(org.id), "org_id": str(org.id)},
        expires_delta=timedelta(minutes=settings.jwt_expire_minutes),
    )
    
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.jwt_expire_minutes * 60,
    )


@router.get("/me", response_model=OrganizationResponse)
async def get_me(
    org: Organization = Depends(get_current_organization),
) -> OrganizationResponse:
    """Get current organization info."""
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        email=org.settings.get("email", ""),
        plan=org.plan,
        created_at=org.created_at.isoformat(),
    )


@router.post("/api-key", response_model=APIKeyResponse)
async def create_api_key(
    org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
) -> APIKeyResponse:
    """Create a new API key."""
    api_key = generate_api_key()
    org.api_key_hash = hash_api_key(api_key)
    await db.commit()
    
    logger = structlog.get_logger(__name__)
    logger.info("API key created", org_id=str(org.id))
    
    return APIKeyResponse(
        api_key=api_key,
        created_at=org.created_at.isoformat(),
    )


@router.delete("/api-key")
async def revoke_api_key(
    org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Revoke current API key."""
    org.api_key_hash = None
    await db.commit()
    
    return {"message": "API key revoked"}


@router.post("/plan", response_model=OrganizationResponse)
async def update_plan(
    request: UpdatePlanRequest,
    org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
) -> OrganizationResponse:
    """Update subscription plan."""
    valid_plans = ["free", "starter", "pro", "enterprise"]
    
    if request.plan not in valid_plans:
        from dee.exceptions import ValidationException
        raise ValidationException(f"Invalid plan. Valid plans: {valid_plans}")
    
    org.plan = request.plan
    await db.commit()
    
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        email=org.settings.get("email", ""),
        plan=org.plan,
        created_at=org.created_at.isoformat(),
    )
