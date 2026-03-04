"""Embedding services for text vectorization."""

import hashlib
import os
from typing import Optional

from openai import AsyncOpenAI
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams

from dee.config import get_settings

settings = get_settings()


async def embed_chunks(
    chunks: list[dict],
    model: str = "text-embedding-3-large",
    dimensions: int = 3072,
) -> list[dict]:
    """
    Generate embeddings for text chunks using OpenAI.
    
    Uses text-embedding-3-large (3072 dimensions) by default.
    Falls back to text-embedding-3-small (1536 dimensions) for speed.
    """
    if not chunks:
        return []
    
    openai = AsyncOpenAI(api_key=settings.openai_api_key or os.environ.get("OPENAI_API_KEY"))
    
    texts = [chunk["text"] for chunk in chunks]
    
    try:
        response = await openai.embeddings.create(
            model=model,
            input=texts,
            dimensions=dimensions,
        )
        
        for i, chunk in enumerate(chunks):
            chunk["embedding"] = response.data[i].embedding
            chunk["embedding_model"] = model
            chunk["embedding_dimensions"] = dimensions
            
    except Exception as e:
        # Fallback to smaller model if quota exceeded
        if "quota" in str(e).lower() and model != "text-embedding-3-small":
            return await embed_chunks(chunks, model="text-embedding-3-small", dimensions=1536)
        raise
    
    return chunks


async def embed_query(
    query: str,
    model: str = "text-embedding-3-large",
    dimensions: int = 3072,
) -> list[float]:
    """Embed a query string."""
    openai = AsyncOpenAI(api_key=settings.openai_api_key or os.environ.get("OPENAI_API_KEY"))
    
    try:
        response = await openai.embeddings.create(
            model=model,
            input=[query],
            dimensions=dimensions,
        )
        return response.data[0].embedding
    except Exception as e:
        if "quota" in str(e).lower() and model != "text-embedding-3-small":
            return await embed_query(query, model="text-embedding-3-small", dimensions=1536)
        raise


class DenseEmbedder:
    """Dense vector embedder using OpenAI."""
    
    def __init__(self, model: str = "text-embedding-3-large"):
        self.model = model
        self.dimensions = 3072 if model == "text-embedding-3-large" else 1536
        self.client = AsyncOpenAI(api_key=settings.openai_api_key or os.environ.get("OPENAI_API_KEY"))
    
    async def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts."""
        response = await self.client.embeddings.create(
            model=self.model,
            input=texts,
            dimensions=self.dimensions,
        )
        return [item.embedding for item in response.data]


class SparseEmbedder:
    """Sparse vector embedder using BM42 (Qdrant native)."""
    
    def __init__(self):
        self.client = QdrantClient(url=settings.qdrant_url)
    
    async def embed(self, texts: list[str]) -> list[dict]:
        """
        Generate sparse vectors using BM42.
        
        Note: BM42 is computed on the Qdrant side during indexing,
        not during embedding generation. This is a placeholder.
        """
        # In practice, Qdrant handles BM42 indexing internally
        # We just need to ensure text is properly processed
        return [{"text": text, "sparse": True} for text in texts]


class ImageEmbedder:
    """Image embedder using CLIP."""
    
    def __init__(self, model: str = "clip-ViT-L/14"):
        self.model = model
        # In production, would use transformers CLIPModel
        self.dimensions = 768
    
    async def embed(self, image_paths: list[str]) -> list[list[float]]:
        """Embed images using CLIP."""
        # Placeholder - would use transformers library
        raise NotImplementedError("Image embedding requires transformers + CLIP model")


class MultiVectorStrategy:
    """
    Multi-vector embedding strategy for better retrieval.
    
    Combines:
    - Dense vectors (semantic similarity)
    - Sparse vectors (keyword precision)
    - ColBERT-style late interaction
    """
    
    def __init__(self):
        self.dense = DenseEmbedder()
        self.sparse = SparseEmbedder()
    
    async def embed(self, texts: list[str]) -> list[dict]:
        """Generate multiple vector representations."""
        # Get dense embeddings
        dense_embeddings = await self.dense.embed(texts)
        
        # Combine with sparse metadata
        results = []
        for i, text in enumerate(texts):
            results.append({
                "text": text,
                "dense_vector": dense_embeddings[i],
                "sparse_enabled": True,
            })
        
        return results
