"""Semantic chunking for documents."""

import hashlib
from typing import Optional


async def semantic_chunker(
    text: str,
    doc_id: str,
    metadata: Optional[dict] = None,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
) -> list[dict]:
    """
    Split text into semantically coherent chunks.
    
    This is a simplified version. In production, use:
    - LlamaIndex's SemanticSplitterNodeParser
    - Or custom embeddings-based splitting
    """
    if not text:
        return []
    
    metadata = metadata or {}
    
    # Simple sentence-based chunking
    # In production, use semantic boundaries detection
    sentences = split_into_sentences(text)
    
    chunks = []
    current_chunk = []
    current_size = 0
    chunk_id = 0
    
    for sentence in sentences:
        sentence_size = len(sentence)
        
        # If adding this sentence exceeds chunk size, save current chunk
        if current_size + sentence_size > chunk_size and current_chunk:
            chunk_text = " ".join(current_chunk)
            chunks.append({
                "chunk_id": f"{doc_id}_{chunk_id}",
                "text": chunk_text,
                "doc_id": doc_id,
                "metadata": {
                    **metadata,
                    "position": chunk_id,
                    "section_path": metadata.get("section_path", ""),
                },
                "content_hash": hashlib.sha256(chunk_text.encode()).hexdigest(),
            })
            
            # Start new chunk with overlap
            overlap_sentences = current_chunk[-(chunk_overlap // 50):] if chunk_overlap > 0 else []
            current_chunk = overlap_sentences + [sentence]
            current_size = sum(len(s) for s in current_chunk)
            chunk_id += 1
        else:
            current_chunk.append(sentence)
            current_size += sentence_size
    
    # Don't forget the last chunk
    if current_chunk:
        chunk_text = " ".join(current_chunk)
        chunks.append({
            "chunk_id": f"{doc_id}_{chunk_id}",
            "text": chunk_text,
            "doc_id": doc_id,
            "metadata": {
                **metadata,
                "position": chunk_id,
                "section_path": metadata.get("section_path", ""),
            },
            "content_hash": hashlib.sha256(chunk_text.encode()).hexdigest(),
        })
    
    return chunks


def split_into_sentences(text: str) -> list[str]:
    """Split text into sentences."""
    import re
    
    # Common sentence-ending punctuation
    sentence_endings = re.compile(r'(?<=[.!?])\s+')
    
    sentences = sentence_endings.split(text)
    
    # Filter out empty sentences
    return [s.strip() for s in sentences if s.strip()]


async def hierarchical_chunker(
    text: str,
    doc_id: str,
    metadata: Optional[dict] = None,
) -> list[dict]:
    """
    Hierarchical chunking that respects document structure.
    
    Splits by:
    1. Document sections (markdown headers, HTML tags)
    2. Paragraphs
    3. Sentences
    """
    import re
    
    metadata = metadata or {}
    chunks = []
    chunk_id = 0
    
    # Split by major sections
    section_pattern = re.compile(r'^(#{1,6})\s+(.+)$', re.MULTILINE)
    sections = section_pattern.split(text)
    
    # First part is intro (before any header)
    current_section = sections[0] if sections else ""
    current_header = ""
    
    for i, part in enumerate(sections[1:], 1):
        if i % 2 == 1:
            # This is a header
            current_header = part.strip()
        else:
            # This is section content
            section_text = part
            
            # Split content into paragraphs
            paragraphs = [p.strip() for p in section_text.split("\n\n") if p.strip()]
            
            for para in paragraphs:
                # Further split long paragraphs
                if len(para) > 1000:
                    para_chunks = await semantic_chunker(
                        para,
                        f"{doc_id}_sec{chunk_id}",
                        {**metadata, "section_path": current_header},
                    )
                    chunks.extend(para_chunks)
                else:
                    chunks.append({
                        "chunk_id": f"{doc_id}_{chunk_id}",
                        "text": para,
                        "doc_id": doc_id,
                        "metadata": {
                            **metadata,
                            "section_path": current_header,
                            "position": chunk_id,
                        },
                        "content_hash": hashlib.sha256(para.encode()).hexdigest(),
                    })
                chunk_id += 1
    
    return chunks
