from pathlib import Path
from typing import List, Dict
import hashlib
import chromadb
from openai import OpenAI
from app.config import OPENAI_API_KEY, EMBEDDING_MODEL, CHROMA_PATH, COLLECTION_NAME

ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_DIR = ROOT / "data" / "knowledge"

def _client():
    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is missing. Copy .env.example to .env and add your key.")
    return OpenAI(api_key=OPENAI_API_KEY)

def _embed(texts: List[str]) -> List[List[float]]:
    client = _client()
    response = client.embeddings.create(model=EMBEDDING_MODEL, input=texts)
    return [item.embedding for item in response.data]

def get_collection():
    client = chromadb.PersistentClient(path=CHROMA_PATH)
    return client.get_or_create_collection(name=COLLECTION_NAME, metadata={"hnsw:space": "cosine"})

def split_text(text: str, chunk_size: int = 1100, overlap: int = 160) -> List[str]:
    text = " ".join(text.split())
    if not text:
        return []
    chunks, start = [], 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start, end)
            if boundary > start + chunk_size // 2:
                end = boundary
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks

def ingest_knowledge() -> int:
    collection = get_collection()
    documents, ids, metadatas = [], [], []
    for path in sorted(KNOWLEDGE_DIR.rglob("*.md")):
        content = path.read_text(encoding="utf-8")
        for index, chunk in enumerate(split_text(content)):
            doc_id = hashlib.sha1(f"{path}:{index}:{chunk}".encode()).hexdigest()
            documents.append(chunk)
            ids.append(doc_id)
            metadatas.append({"source": str(path.relative_to(ROOT)), "chunk": index})
    if not documents:
        return 0
    embeddings = []
    batch_size = 64
    for i in range(0, len(documents), batch_size):
        embeddings.extend(_embed(documents[i:i+batch_size]))
    collection.upsert(ids=ids, documents=documents, metadatas=metadatas, embeddings=embeddings)
    return len(documents)

def retrieve(question: str, top_k: int = 5) -> List[Dict]:
    collection = get_collection()
    if collection.count() == 0:
        return []
    query_embedding = _embed([question])[0]
    result = collection.query(query_embeddings=[query_embedding], n_results=min(top_k, collection.count()))
    found = []
    for i, doc in enumerate(result.get("documents", [[]])[0]):
        found.append({
            "text": doc,
            "source": result.get("metadatas", [[]])[0][i].get("source", "local knowledge"),
            "distance": result.get("distances", [[]])[0][i] if result.get("distances") else None,
        })
    return found
