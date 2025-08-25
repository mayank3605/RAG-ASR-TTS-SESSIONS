# import uuid
# from db import get_collection
# from splitter import chunk_text

# def ingest_text(text: str, source: str):
#     chunks = chunk_text(text)
#     file_id = str(uuid.uuid4())   # unique file_id for this PDF
#     ids = [str(uuid.uuid4()) for _ in chunks]
#     collection = get_collection()

#     collection.add(
#         ids=ids,
#         documents=chunks,
#         metadatas=[
#             {"file_id": file_id, "source": source, "chunk": i}
#             for i in range(len(chunks))
#         ]
#     )
#     return file_id, len(chunks)



# ingest.py
import uuid
from db import get_collection
from splitter import chunk_text

def ingest_text(text: str, source: str):
    if not text.strip():
        raise ValueError("No text found")

    chunks = chunk_text(text)
    file_id = str(uuid.uuid4())
    ids = [str(uuid.uuid4()) for _ in chunks]
    collection = get_collection()

    collection.add(
        ids=ids,
        documents=chunks,
        metadatas=[{"file_id": file_id, "source": source, "chunk": i} for i in range(len(chunks))]
    )

    return file_id, len(chunks)
