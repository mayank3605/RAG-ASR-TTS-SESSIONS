# from fastapi import FastAPI, UploadFile, File, HTTPException, Form, Query
# from fastapi.responses import StreamingResponse, JSONResponse
# from pydantic import BaseModel
# from transformers import pipeline
# from typing import Optional, Dict, Any, List
# import os, uuid, io, tempfile, shutil
# import requests
# from bs4 import BeautifulSoup

# # RAG helpers
# from utlis import extract_text_from_pdf
# from ingest import ingest_text
# from db import get_collection, reset_collection

# # ASR / TTS deps
# from pydub import AudioSegment
# import speech_recognition as sr
# from gtts import gTTS

# app = FastAPI()

# # ---- Chroma + LLM ----
# collection = get_collection()
# generator = pipeline("text2text-generation", model="google/flan-t5-small")

# # =========================
# # Schemas
# # =========================
# class AskRequest(BaseModel):
#     question: str

# # =========================
# # Routes
# # =========================
# @app.get("/")
# def home():
#     return {"message": "welcome"}

# # ----------- Ingest PDF or URL (form-data) -------------
# @app.post("/ingest")
# async def ingest(
#     file: UploadFile = File(None),
#     url: str = Form(None)
# ):
#     text = ""
#     source_name = ""
#     source_type = ""

#     # Case 1: PDF file provided
#     if file is not None and getattr(file, "filename", ""):
#         if not file.filename.lower().endswith(".pdf"):
#             raise HTTPException(status_code=400, detail="Only PDF supported")
#         # Save temp
#         tmp_path = f"temp_{uuid.uuid4()}.pdf"
#         try:
#             with open(tmp_path, "wb") as f:
#                 f.write(await file.read())
#             text = extract_text_from_pdf(tmp_path)
#             if not text.strip():
#                 raise HTTPException(status_code=400, detail="No text extracted from PDF")
#             source_name = file.filename
#             source_type = "pdf"
#         finally:
#             # Ensure delete even if errors
#             if os.path.exists(tmp_path):
#                 try:
#                     os.remove(tmp_path)
#                 except PermissionError:
#                     pass

#     # Case 2: URL provided
#     elif url is not None and url.strip():
#         try:
#             resp = requests.get(url, timeout=15)
#             resp.raise_for_status()
#             soup = BeautifulSoup(resp.text, "html.parser")
#             text = soup.get_text(separator=" ", strip=True)
#             if not text.strip():
#                 raise HTTPException(status_code=400, detail="No text extracted from URL")
#             source_name = url
#             source_type = "url"
#         except Exception as e:
#             raise HTTPException(status_code=400, detail=f"Failed to fetch URL: {str(e)}")

#     else:
#         raise HTTPException(status_code=400, detail="Either file or url must be provided (form-data)")

#     # Store in Chroma
#     file_id, chunks_added = ingest_text(text, source_name)

#     return {
#         "status": "ingested",
#         "file_id": file_id,
#         "source": source_name,
#         "source_type": source_type,
#         "chunks_added": chunks_added
#     }

# # ----------- Ask Question (RAG) -------------

# # ----------- Ask Question (RAG) -------------
# @app.post("/ask")
# def ask(req: AskRequest, file_id: str = Query(None, description="Optional file_id to filter context")):
#     q = (req.question or "").strip()
#     if not q:
#         raise HTTPException(status_code=400, detail="Empty question")

#     try:
#         # 1) Fetch top matching chunks from Chroma
#         where_filter = {"file_id": file_id} if file_id else {}
#         results = collection.query(
#             query_texts=[q],
#             n_results=3,
#             where=where_filter
#         )
#         docs = results.get("documents", [[]])[0]
#         if not docs:
#             raise HTTPException(status_code=404, detail="No relevant context found")

#         # 2) Prepare context for LLM
#         context = "\n\n".join(docs)
#         prompt = f"Answer the question based only on the context below:\n\nContext:\n{context}\n\nQuestion: {q}\nAnswer:"

#         # 3) Generate answer using FLAN-T5
#         output = generator(prompt, max_length=256, num_return_sequences=1)
#         answer = (output[0]["generated_text"] or "").strip()

#         return {"answer": answer, "context_used": docs}

#     except HTTPException:
#         raise
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"Ask Error: {str(e)}")



# # ----------- List all files -------------
# @app.get("/files")
# def list_files():
#     try:
#         results = collection.get(include=["metadatas"])
#         files: Dict[str, str] = {}
#         for meta in results.get("metadatas", []):
#             if meta and meta.get("file_id") and meta.get("source"):
#                 files[meta["file_id"]] = meta["source"]
#         return {
#             "files": [{"file_id": fid, "filename": fname} for fid, fname in files.items()],
#             "count": len(files)
#         }
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# # ----------- Delete by file_id -------------
# @app.delete("/delete")
# def delete_file(file_id: str = Query(..., description="ID of the file to delete")):
#     try:
#         results = collection.get(where={"file_id": file_id})
#         ids = results.get("ids", [])
#         if not ids:
#             raise HTTPException(status_code=404, detail="No documents found for this file_id")
#         collection.delete(ids=ids)
#         return {"status": "deleted", "file_id": file_id, "deleted_count": len(ids)}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# # ----------- Reset Collection -------------
# @app.delete("/reset")
# def reset():
#     try:
#         reset_collection()
#         return {"status": "success", "message": "Collection reset successfully"}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# # ----------- TTS (gTTS -> MP3) -------------
# @app.post("/tts")
# async def tts(text: str = Form(...)):
#     t = (text or "").strip()
#     if not t:
#         raise HTTPException(status_code=400, detail="Text is empty")
#     try:
#         tts_obj = gTTS(t, lang="en")
#         buf = io.BytesIO()
#         tts_obj.write_to_fp(buf)
#         buf.seek(0)
#         return StreamingResponse(buf, media_type="audio/mpeg", headers={
#             "Content-Disposition": 'inline; filename="tts.mp3"'
#         })
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"TTS Error: {str(e)}")

# # ----------- ASR (SpeechRecognition + FFmpeg/PyDub) -------------
# @app.post("/asr")
# async def asr(file: UploadFile = File(...)):
#     """
#     Accept any common audio (mp3/m4a/wav/ogg), convert to 16kHz mono WAV via FFmpeg,
#     then transcribe with SpeechRecognition (Google Web Speech API).
#     """
#     # 1) Save original upload
#     src_tmp = None
#     wav_tmp = None
#     try:
#         suffix = os.path.splitext(file.filename or "")[1] or ".audio"
#         with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as src:
#             data = await file.read()
#             src.write(data)
#             src_tmp = src.name

#         # 2) Convert to 16kHz mono WAV using PyDub (FFmpeg must be in PATH)
#         audio = AudioSegment.from_file(src_tmp)
#         with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as dst:
#             wav_tmp = dst.name
#         audio.set_channels(1).set_frame_rate(16000).export(wav_tmp, format="wav")

#         # 3) SpeechRecognition transcription
#         recognizer = sr.Recognizer()
#         with sr.AudioFile(wav_tmp) as source:
#             audio_data = recognizer.record(source)

#         try:
#             text = recognizer.recognize_google(audio_data, language="en-US")
#         except sr.UnknownValueError:
#             text = ""
#         except sr.RequestError as e:
#             raise HTTPException(status_code=502, detail=f"ASR provider error: {str(e)}")

#         return {"transcript": text}

#     except HTTPException:
#         raise
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"ASR Error: {str(e)}")
#     finally:
#         # 4) Cleanup temp files (Windows-safe)
#         for p in [src_tmp, wav_tmp]:
#             if p and os.path.exists(p):
#                 try:
#                     os.remove(p)
#                 except PermissionError:
#                     # fallback: schedule delete on exit
#                     try:
#                         os.replace(p, p + ".delete_me")
#                     except Exception:
#                         pass


# backend/main.py
# backend/main.py
from fastapi import FastAPI, UploadFile, File, HTTPException, Form, Query, Body
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from transformers import pipeline
from typing import Dict, Optional
from urllib.parse import unquote
import os, uuid, io, tempfile, requests, traceback

# Helpers (make sure these modules exist in backend/)
from utlis import extract_text_from_pdf, scrape_website
from ingest import ingest_text
from db import get_collection, reset_collection
from session_store import (
    create_session, get_session, add_file_to_session,
    remove_file_from_session, add_chat_to_session
)

# ASR/TTS
from pydub import AudioSegment
import speech_recognition as sr
from gtts import gTTS

app = FastAPI(title="RAG + ASR + TTS (Sessioned)")

# Allow frontend access (Streamlit, etc.)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

# small LLM generator (you already used this)
generator = pipeline("text2text-generation", model="google/flan-t5-small")

class AskRequest(BaseModel):
    question: str

@app.get("/")
def home():
    return {"message": "Welcome to RAG + ASR + TTS API"}

# =====================
# SESSION MANAGEMENT
# =====================
@app.post("/create_session")
def create_new_session():
    return {"session_id": create_session()}

@app.get("/session_data")
def session_data(session_id: str = Query(...)):
    s = get_session(session_id)
    if s is None:
        raise HTTPException(status_code=400, detail="Invalid session_id")
    return s

# =====================
# INGEST (File or URL)
# =====================
@app.post("/ingest")
async def ingest(
    session_id: str = Form(...),
    file: UploadFile = File(None),
    url: str = Form(None)
):
    # session validation
    if get_session(session_id) is None:
        raise HTTPException(status_code=400, detail="Invalid session_id")

    text, source_name, source_type = "", "", ""

    # PDF Upload
    if file is not None and getattr(file, "filename", ""):
        if not file.filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="Only PDF files supported")
        tmp_path = f"temp_{uuid.uuid4()}.pdf"
        try:
            with open(tmp_path, "wb") as f:
                f.write(await file.read())
            text = extract_text_from_pdf(tmp_path)
            if not text.strip():
                raise HTTPException(status_code=400, detail="No text extracted from PDF")
            source_name, source_type = file.filename, "pdf"
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except PermissionError:
                    pass

    # URL Ingestion
    elif url and url.strip():
        try:
            r = requests.get(url, timeout=15)
            if r.status_code != 200:
                raise HTTPException(status_code=400, detail="Failed to fetch URL")
            # prefer structured scrape, fallback to raw text
            text = scrape_website(url) or r.text
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"URL fetch error: {str(e)}")
        if not text.strip():
            raise HTTPException(status_code=400, detail="No text extracted from URL")
        source_name, source_type = url, "url"

    else:
        raise HTTPException(status_code=400, detail="Either file or url must be provided")

    # Vector DB ingestion (ingest_text should create stable file_id)
    try:
        file_id, chunks_added = ingest_text(text, source_name, session_id=session_id)
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Ingest error: {str(e)}")

    # register file in session (human-readable)
    add_file_to_session(session_id, {
        "file_id": file_id, "file_name": source_name, "source": source_type
    })

    return {
        "status": "ingested",
        "file_id": file_id,
        "file_name": source_name,
        "source_type": source_type,
        "chunks_added": chunks_added,
        "session_id": session_id
    }

# =====================
# ASK (Contextual QA)
# =====================
@app.post("/ask")
def ask(
    req: AskRequest = Body(...),
    session_id: str = Query(...),
    file_id: Optional[str] = Query(None)
):
    q = req.question.strip()
    if not q:
        raise HTTPException(status_code=400, detail="Empty question")
    if get_session(session_id) is None:
        raise HTTPException(status_code=400, detail="Invalid session_id")

    try:
        collection = get_collection()

        # Build ChromaDB-compatible where filter.
        # Use $eq inside each operand so ChromaDB accepts it.
        if file_id:
            where_filter = {
                "$and": [
                    {"session_id": {"$eq": session_id}},
                    {"file_id": {"$eq": file_id}}
                ]
            }
            # Ensure the requested file actually belongs to this session
            s = get_session(session_id)
            if not any(f["file_id"] == file_id for f in s["files"]):
                raise HTTPException(status_code=403, detail="File not in this session")
        else:
            where_filter = {"session_id": {"$eq": session_id}}

        # Query the collection
        results = collection.query(query_texts=[q], n_results=3, where=where_filter)

        # results.get("documents") -> list of lists (per query)
        docs = results.get("documents", [[]])[0]
        if not docs:
            # no relevant context found: return 404 with helpful message
            return JSONResponse({"answer": "No relevant context found", "context_used": []}, status_code=404)

        # Build prompt using only context
        context = "\n\n".join(docs)
        prompt = (
            "Answer ONLY from this context. If unknown, reply 'I don't know'.\n\n"
            f"Context:\n{context}\n\nQuestion: {q}\nAnswer:"
        )

        # Generate answer
        output = generator(prompt, max_length=256, num_return_sequences=1)
        answer = (output[0].get("generated_text") or output[0].get("text") or "").strip()

        # Add to session chat history
        add_chat_to_session(session_id, "user", q)
        add_chat_to_session(session_id, "assistant", answer)

        return {"answer": answer, "context_used": docs}

    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Ask Error: {str(e)}")

# =====================
# FILE LISTING & DELETE
# =====================
@app.get("/files")
def list_files(session_id: Optional[str] = Query(None)):
    try:
        collection = get_collection()
        if session_id:
            s = get_session(session_id)
            if not s:
                raise HTTPException(status_code=400, detail="Invalid session_id")
            return {"files": s["files"], "count": len(s["files"])}

        # fallback: list all unique file_ids from metadatas
        results = collection.get(include=["metadatas"])
        files: Dict[str, str] = {}
        for meta in results.get("metadatas", []):
            if meta and meta.get("file_id") and meta.get("source"):
                files[meta["file_id"]] = meta["source"]
        return {"files": [{"file_id": fid, "file_name": fname} for fid, fname in files.items()], "count": len(files)}

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/delete")
def delete_file(file_id: str = Query(..., description="File ID to delete"),
                session_id: str = Query(..., description="Session ID")):
    # normalize URL-encoded file_id
    file_id = unquote(file_id)

    # validate session
    session = get_session(session_id)
    if session is None:
        raise HTTPException(status_code=400, detail="Invalid session_id")

    # ensure file belongs to session
    if not any(f["file_id"] == file_id for f in session["files"]):
        raise HTTPException(status_code=403, detail=f"File '{file_id}' not found in this session")

    try:
        collection = get_collection()
        # Use AND filter to find documents for this file within this session
        where_filter = {
            "$and": [
                {"session_id": {"$eq": session_id}},
                {"file_id": {"$eq": file_id}}
            ]
        }
        results = collection.get(where=where_filter)
        ids = results.get("ids", [])

        if not ids:
            raise HTTPException(status_code=404, detail=f"No documents found in DB for file_id '{file_id}'")

        collection.delete(ids=ids)
        remove_file_from_session(session_id, file_id)

        return {"status": "deleted", "file_id": file_id, "deleted_count": len(ids)}

    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Delete failed: {str(e)}")

@app.delete("/reset")
def reset():
    try:
        reset_collection()
        return {"status": "success", "message": "Collection reset successfully"}
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

# =====================
# TTS (Text-to-Speech)
# =====================
@app.post("/tts")
async def tts(text: str = Form(...)):
    t = text.strip()
    if not t:
        raise HTTPException(status_code=400, detail="Empty text")
    try:
        tts_obj = gTTS(t, lang="en")
        buf = io.BytesIO()
        tts_obj.write_to_fp(buf)
        buf.seek(0)
        return StreamingResponse(buf, media_type="audio/mpeg", headers={"Content-Disposition": 'inline; filename="tts.mp3"'})
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"TTS Error: {str(e)}")

# =====================
# ASR (Speech-to-Text)
# =====================
@app.post("/asr")
async def asr(file: UploadFile = File(...)):
    src_tmp, wav_tmp = None, None
    try:
        suffix = os.path.splitext(file.filename or "")[1] or ".audio"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as src:
            src.write(await file.read())
            src_tmp = src.name

        audio = AudioSegment.from_file(src_tmp)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as dst:
            wav_tmp = dst.name
        audio.set_channels(1).set_frame_rate(16000).export(wav_tmp, format="wav")

        recognizer = sr.Recognizer()
        with sr.AudioFile(wav_tmp) as source:
            audio_data = recognizer.record(source)

        try:
            text = recognizer.recognize_google(audio_data, language="en-US")
        except sr.UnknownValueError:
            text = ""
        except sr.RequestError as e:
            traceback.print_exc()
            raise HTTPException(status_code=502, detail=f"ASR provider error: {str(e)}")

        return {"transcript": text}
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"ASR Error: {str(e)}")
    finally:
        for p in [src_tmp, wav_tmp]:
            if p and os.path.exists(p):
                try:
                    os.remove(p)
                except PermissionError:
                    pass
