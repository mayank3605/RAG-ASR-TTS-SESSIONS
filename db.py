# import chromadb
# from chromadb.utils import embedding_functions

# PERSIST_DIR = "./chroma_db"
# COLLECTION_NAME = "docs"
# EMBED_MODEL = "all-MiniLM-L6-v2"

# client = chromadb.PersistentClient(path=PERSIST_DIR)
# ef = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL)

# try:
#     collection = client.get_collection(COLLECTION_NAME, embedding_function=ef)
# except:
#     collection = client.create_collection(COLLECTION_NAME, embedding_function=ef)

# def get_collection():
#     return collection

import chromadb
from chromadb.utils import embedding_functions

PERSIST_DIR = "./chroma_db"
COLLECTION_NAME = "docs"
EMBED_MODEL = "all-MiniLM-L6-v2"

# Persistent client
client = chromadb.PersistentClient(path=PERSIST_DIR)
ef = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL)

# Always ensure collection exists
def get_collection():
    try:
        collection = client.get_collection(COLLECTION_NAME, embedding_function=ef)
    except:
        collection = client.create_collection(COLLECTION_NAME, embedding_function=ef)
    return collection


# Explicit reset function (for API)
def reset_collection():
    try:
        client.delete_collection(COLLECTION_NAME)
    except:
        pass  # ignore if not exists
    return client.create_collection(COLLECTION_NAME, embedding_function=ef)
