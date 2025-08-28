# backend/db.py
import os

try:
    import chromadb
    from chromadb.config import Settings
except Exception as e:
    raise ImportError("Please install chromadb (`pip install chromadb`) to use this project.") from e

CHROMA_COLLECTION_NAME = os.environ.get("CHROMA_COLLECTION_NAME", "documents")
CHROMA_DB_DIR = os.environ.get("CHROMA_DB_DIR", "./chroma_db")

_client = None
_collection = None

def get_client():
    """Return a persistent Chroma client (auto-saves to disk)."""
    global _client
    if _client is None:
        # Persistent client (no .persist() needed)
        _client = chromadb.PersistentClient(path=CHROMA_DB_DIR)
    return _client

def get_collection():
    """Create or get the documents collection."""
    global _collection
    if _collection is None:
        client = get_client()
        _collection = client.get_or_create_collection(CHROMA_COLLECTION_NAME)
    return _collection

def reset_collection():
    """Reset the collection (drop + recreate)."""
    client = get_client()
    try:
        client.delete_collection(CHROMA_COLLECTION_NAME)
    except Exception:
        pass
    client.create_collection(CHROMA_COLLECTION_NAME)
