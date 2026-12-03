def chunk_text(text: str, size: int = 800, overlap: int = 120) -> list[str]:
    cleaned = " ".join((text or "").split())
    if not cleaned:
        return []
    if overlap >= size:
        overlap = size // 5
    chunks = []
    start = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + size)
        chunks.append(cleaned[start:end])
        if end == len(cleaned):
            break
        start = end - overlap
    return chunks
