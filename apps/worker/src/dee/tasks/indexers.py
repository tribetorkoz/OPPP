"""Indexing services for Qdrant, Neo4j, and PostgreSQL."""

import uuid
from typing import Optional

from neo4j import AsyncGraphDatabase
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, Filter, PointStruct, VectorParams

from dee.config import get_settings

settings = get_settings()


async def ensure_qdrant_collection(org_id: str, collection_name: Optional[str] = None) -> str:
    """Ensure Qdrant collection exists for organization."""
    client = AsyncQdrantClient(url=settings.qdrant_url)
    
    if collection_name is None:
        collection_name = f"org_{org_id}_documents"
    
    collections = await client.get_collections()
    collection_names = [c.name for c in collections.collections]
    
    if collection_name not in collection_names:
        await client.create_collection(
            collection_name=collection_name,
            vectors_config={
                "dense": VectorParams(size=3072, distance=Distance.COSINE),
            },
        )
    
    return collection_name


async def index_chunks_to_qdrant(
    org_id: str,
    chunks: list[dict],
    collection_name: Optional[str] = None,
) -> int:
    """
    Index document chunks to Qdrant vector database.
    
    Returns the number of indexed chunks.
    """
    if not chunks:
        return 0
    
    client = AsyncQdrantClient(url=settings.qdrant_url)
    
    # Ensure collection exists
    collection_name = await ensure_qdrant_collection(org_id, collection_name)
    
    # Prepare points
    points = []
    for chunk in chunks:
        if "embedding" not in chunk:
            continue
            
        point = PointStruct(
            id=chunk.get("chunk_id", str(uuid.uuid4())),
            vector={"dense": chunk["embedding"]},
            payload={
                "text": chunk["text"],
                "doc_id": chunk.get("doc_id", ""),
                "org_id": org_id,
                "content_hash": chunk.get("content_hash", ""),
                "page_number": chunk.get("metadata", {}).get("page_number"),
                "section_path": chunk.get("metadata", {}).get("section_path", ""),
                "position": chunk.get("metadata", {}).get("position", 0),
                "topics": chunk.get("topics", []),
                "entities": chunk.get("entities", []),
                "importance_score": chunk.get("importance_score", 0.5),
                "freshness_score": chunk.get("freshness_score", 1.0),
                "content_type": chunk.get("content_type", "general"),
            },
        )
        points.append(point)
    
    # Batch upsert
    if points:
        await client.upsert(
            collection_name=collection_name,
            points=points,
        )
    
    return len(points)


async def search_qdrant(
    org_id: str,
    query_vector: list[float],
    collection_name: Optional[str] = None,
    top_k: int = 10,
    filters: Optional[dict] = None,
) -> list[dict]:
    """Search Qdrant for similar chunks."""
    client = AsyncQdrantClient(url=settings.qdrant_url)
    
    if collection_name is None:
        collection_name = f"org_{org_id}_documents"
    
    # Build filter
    query_filter = None
    if filters:
        must_conditions = []
        for key, value in filters.items():
            must_conditions.append({
                "key": key,
                "match": {"value": value}
            })
        if must_conditions:
            query_filter = Filter(**{"must": must_conditions})
    
    results = await client.search(
        collection_name=collection_name,
        query_vector=query_vector,
        limit=top_k,
        with_payload=True,
        query_filter=query_filter,
    )
    
    return [
        {
            "id": r.id,
            "score": r.score,
            "text": r.payload.get("text", ""),
            "doc_id": r.payload.get("doc_id"),
            "page_number": r.payload.get("page_number"),
            "section_path": r.payload.get("section_path"),
            "importance_score": r.payload.get("importance_score", 0.5),
            "freshness_score": r.payload.get("freshness_score", 1.0),
        }
        for r in results
    ]


async def index_entities_to_neo4j(
    org_id: str,
    doc_id: str,
    entities: list[dict],
    text_context: Optional[str] = None,
) -> int:
    """
    Index entities and relationships to Neo4j knowledge graph.
    
    Returns the number of entities indexed.
    """
    if not entities:
        return 0
    
    driver = AsyncGraphDatabase.driver(
        settings.neo4j_url,
        auth=(settings.neo4j_user, settings.neo4j_password),
    )
    
    async with driver.session(database="neo4j") as session:
        # Create document node
        await session.run(
            """
            MERGE (d:Document {id: $doc_id, org_id: $org_id})
            SET d.updated_at = timestamp()
            """,
            doc_id=doc_id,
            org_id=org_id,
        )
        
        # Process entities
        for entity in entities:
            entity_name = entity.get("name", "")
            entity_type = entity.get("type", "Concept")
            
            if not entity_name:
                continue
            
            # Create entity node
            await session.run(
                """
                MERGE (e:Entity {name: $name, org_id: $org_id})
                SET e.type = $type,
                    e.canonical_name = $name,
                    e.updated_at = timestamp()
                """,
                name=entity_name,
                org_id=org_id,
                type=entity_type,
            )
            
            # Link document to entity
            await session.run(
                """
                MATCH (d:Document {id: $doc_id, org_id: $org_id})
                MATCH (e:Entity {name: $entity_name, org_id: $org_id})
                MERGE (e)-[:APPEARED_IN]->(d)
                """,
                doc_id=doc_id,
                org_id=org_id,
                entity_name=entity_name,
            )
            
            # Process relationships
            relationships = entity.get("relationships", [])
            for rel in relationships:
                target = rel.get("target", "")
                rel_type = rel.get("type", "RELATED_TO")
                
                if target:
                    await session.run(
                        """
                        MATCH (e:Entity {name: $entity_name, org_id: $org_id})
                        MERGE (t:Entity {name: $target, org_id: $org_id})
                        MERGE (e)-[r:RELATED_TO {type: $rel_type}]->(t)
                        SET r.updated_at = timestamp()
                        """,
                        entity_name=entity_name,
                        org_id=org_id,
                        target=target,
                        rel_type=rel_type,
                    )
    
    await driver.close()
    
    return len(entities)


async def get_graph_neighbors(
    org_id: str,
    entity_name: str,
    depth: int = 2,
    limit: int = 50,
) -> list[dict]:
    """Get neighboring entities from knowledge graph."""
    driver = AsyncGraphDatabase.driver(
        settings.neo4j_url,
        auth=(settings.neo4j_user, settings.neo4j_password),
    )
    
    async with driver.session(database="neo4j") as session:
        result = await session.run(
            f"""
            MATCH path = (e:Entity {{name: $name, org_id: $org_id}})-[r:RELATED_TO|MENTIONS|LOCATED_IN|WORKS_AT|APPEARS_IN*1..{depth}]-(neighbor:Entity)
            WHERE neighbor.org_id = $org_id
            WITH path, r, neighbor
            LIMIT $limit
            UNWIND relationships(path) as rel
            RETURN startNode(rel).name as source, endNode(rel).name as target,
                   type(rel) as type, rel.weight as weight
            """,
            name=entity_name,
            org_id=org_id,
            limit=limit,
        )
        
        records = await result.data()
    
    await driver.close()
    
    return [
        {
            "source": r["source"],
            "target": r["target"],
            "type": r["type"],
            "weight": r.get("weight", 1.0),
        }
        for r in records
    ]
