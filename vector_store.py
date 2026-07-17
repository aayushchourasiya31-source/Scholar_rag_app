"""
Thin wrapper around a local, persistent ChromaDB instance. One collection
per uploaded document (named after its document id) keeps retrieval from
ever mixing chunks across different files.
"""
import chromadb
from config import CHROMA_PERSIST_DIR, TOP_K_RESULTS
import cohere_service

_client = None


def get_chroma_client():
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
    return _client


def _collection_name(document_id: str) -> str:
    return f"doc_{document_id}"


def add_chunks(document_id: str, chunks: list[dict]):
    client = get_chroma_client()
    collection = client.get_or_create_collection(name=_collection_name(document_id))
    texts = [c["text"] for c in chunks]
    embeddings = cohere_service.embed_documents(texts)
    collection.add(
        ids=[c["chunk_id"] for c in chunks],
        embeddings=embeddings,
        documents=texts,
        metadatas=[{"page": c["page"]} for c in chunks],
    )


def query(document_id: str, question: str, top_k: int = TOP_K_RESULTS) -> list[dict]:
    client = get_chroma_client()
    try:
        collection = client.get_collection(name=_collection_name(document_id))
    except Exception:
        return []
    query_embedding = cohere_service.embed_query(question)
    results = collection.query(query_embeddings=[query_embedding], n_results=top_k)
    chunks = []
    if results and results.get("documents"):
        docs = results["documents"][0]
        metas = results["metadatas"][0]
        for text, meta in zip(docs, metas):
            chunks.append({"text": text, "page": meta.get("page")})
    return chunks


def delete_collection(document_id: str):
    client = get_chroma_client()
    try:
        client.delete_collection(name=_collection_name(document_id))
    except Exception:
        pass
