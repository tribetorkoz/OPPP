"""Knowledge Graph API routes."""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from dee.api.v1.routes.ingest import OrganizationDep, get_current_org
from dee.config import get_settings
from dee.database import get_db
from dee.models import Organization

router = APIRouter()
settings = get_settings()


# Pydantic schemas
class EntityResponse(BaseModel):
    """Entity in knowledge graph."""

    id: str
    name: str
    type: str
    aliases: list[str]
    document_count: int


class RelationshipResponse(BaseModel):
    """Relationship between entities."""

    source: str
    target: str
    type: str
    weight: float
    context: Optional[str]


class GraphQueryRequest(BaseModel):
    """Graph query request."""

    entity_name: Optional[str] = None
    entity_type: Optional[str] = None
    depth: int = 2
    limit: int = 50


async def get_neo4j_driver():
    """Get Neo4j driver."""
    from neo4j import AsyncGraphDatabase
    
    return AsyncGraphDatabase.driver(
        settings.neo4j_url,
        auth=(settings.neo4j_user, settings.neo4j_password),
    )


@router.get("/entities", response_model=list[EntityResponse])
async def list_entities(
    org_id: uuid.UUID,
    entity_type: Optional[str] = None,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_org),
) -> list[EntityResponse]:
    """List entities in the knowledge graph."""
    
    driver = await get_neo4j_driver()
    async with driver.session(database="neo4j") as session:
        query = """
        MATCH (e:Entity {org_id: $org_id})
        """
        if entity_type:
            query += " WHERE e.type = $entity_type "
        query += """
        OPTIONAL MATCH (e)-[:MENTIONS]-(:Chunk)-[:CONTAINS]->(d:Document)
        WITH e, count(DISTINCT d) as doc_count
        RETURN e.name as name, e.type as type, e.aliases as aliases, doc_count
        ORDER BY doc_count DESC
        LIMIT $limit
        """
        
        params = {"org_id": str(org_id), "entity_type": entity_type, "limit": limit}
        result = await session.run(query, **params)
        records = await result.data()
    
    await driver.close()
    
    return [
        EntityResponse(
            id=r["name"],
            name=r["name"],
            type=r["type"],
            aliases=r.get("aliases", []),
            document_count=r["doc_count"],
        )
        for r in records
    ]


@router.get("/entities/{entity_name}", response_model=EntityResponse)
async def get_entity(
    entity_name: str,
    org_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_org),
) -> EntityResponse:
    """Get a specific entity."""
    
    driver = await get_neo4j_driver()
    async with driver.session(database="neo4j") as session:
        query = """
        MATCH (e:Entity {org_id: $org_id, name: $name})
        OPTIONAL MATCH (e)-[:MENTIONS]-(:Chunk)-[:CONTAINS]->(d:Document)
        WITH e, count(DISTINCT d) as doc_count
        RETURN e.name as name, e.type as type, e.aliases as aliases, doc_count
        """
        
        result = await session.run(
            query, org_id=str(org_id), name=entity_name
        )
        record = await result.single()
    
    await driver.close()
    
    if not record:
        from dee.exceptions import NotFoundException
        raise NotFoundException("Entity", entity_name)
    
    return EntityResponse(
        id=record["name"],
        name=record["name"],
        type=record["type"],
        aliases=record.get("aliases", []),
        document_count=record["doc_count"],
    )


@router.get("/entities/{entity_name}/neighbors", response_model=list[RelationshipResponse])
async def get_entity_neighbors(
    entity_name: str,
    org_id: uuid.UUID,
    depth: int = 2,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_org),
) -> list[RelationshipResponse]:
    """Get entities related to a given entity."""
    
    driver = await get_neo4j_driver()
    async with driver.session(database="neo4j") as session:
        query = f"""
        MATCH path = (e:Entity {{org_id: $org_id, name: $name}})-[r:RELATED_TO|MENTIONS|LOCATED_IN|WORKS_AT|APPEARS_IN*1..{depth}]-(neighbor:Entity)
        WHERE neighbor.org_id = $org_id
        WITH path, r, neighbor
        LIMIT $limit
        UNWIND relationships(path) as rel
        RETURN startNode(rel).name as source, endNode(rel).name as target,
               type(rel) as type, rel.weight as weight, rel.context as context
        """
        
        result = await session.run(
            query,
            org_id=str(org_id),
            name=entity_name,
            limit=limit,
        )
        records = await result.data()
    
    await driver.close()
    
    return [
        RelationshipResponse(
            source=r["source"],
            target=r["target"],
            type=r["type"],
            weight=r.get("weight", 1.0),
            context=r.get("context"),
        )
        for r in records
    ]


@router.get("/search")
async def search_graph(
    org_id: uuid.UUID,
    query: str,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
    org: Organization = Depends(get_current_org),
) -> dict:
    """Search the knowledge graph."""
    
    driver = await get_neo4j_driver()
    async with driver.session(database="neo4j") as session:
        # Search entities by name or aliases
        entity_query = """
        MATCH (e:Entity {org_id: $org_id})
        WHERE e.name CONTAINS $query OR any(alias IN e.aliases WHERE alias CONTAINS $query)
        RETURN e.name as name, e.type as type, 'entity' as result_type
        LIMIT $limit
        """
        
        result = await session.run(
            entity_query,
            org_id=str(org_id),
            query=query,
            limit=limit,
        )
        entity_results = await result.data()
    
    await driver.close()
    
    return {"results": entity_results}
