# # ingest.py
# import uuid
# from db import get_collection
# from splitter import chunk_text

# def ingest_text(text: str, source: str):
#     if not text.strip():
#         raise ValueError("No text found")

#     chunks = chunk_text(text)
#     file_id = str(uuid.uuid4())
#     ids = [str(uuid.uuid4()) for _ in chunks]
#     collection = get_collection()

#     collection.add(
#         ids=ids,
#         documents=chunks,
#         metadatas=[{"file_id": file_id, "source": source, "chunk": i} for i in range(len(chunks))]
#     )

#     return file_id, len(chunks)


# backend/ingest.py
import uuid
import hashlib
from db import get_collection
from splitter import chunk_text

def _file_id_from_source(source_name: str) -> str:
    # Stable ID for a source (filename or URL)
    return hashlib.md5(source_name.encode("utf-8")).hexdigest()

def ingest_text(text: str, source: str, session_id: str = None):
    """
    Ingest text into ChromaDB.
    Returns (file_id, number_of_chunks)
    Each chunk's metadata includes file_id, source, chunk index, and session_id (if provided).
    """
    if not text or not text.strip():
        raise ValueError("No text to ingest")

    chunks = chunk_text(text)
    file_id = _file_id_from_source(source)
    ids = [str(uuid.uuid4()) for _ in chunks]
    metadatas = []
    for i in range(len(chunks)):
        meta = {"file_id": file_id, "source": source, "chunk": i}
        if session_id:
            meta["session_id"] = session_id
        metadatas.append(meta)

    collection = get_collection()
    collection.add(ids=ids, documents=chunks, metadatas=metadatas)

    return file_id, len(chunks)
