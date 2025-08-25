from fastapi import FastAPI, UploadFile, File, HTTPException, Form, Query
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel
from transformers import pipeline
from typing import Optional, Dict, Any, List
import os, uuid, io, tempfile, shutil
import requests
from bs4 import BeautifulSoup

# RAG helpers
from utlis import extract_text_from_pdf
from ingest import ingest_text
from db import get_collection, reset_collection

# ASR / TTS deps
from pydub import AudioSegment
import speech_recognition as sr
from gtts import gTTS

app = FastAPI()

# ---- Chroma + LLM ----
collection = get_collection()
generator = pipeline("text2text-generation", model="google/flan-t5-small")

# =========================
# Schemas
# =========================
class AskRequest(BaseModel):
    question: str

# =========================
# Routes
# =========================
@app.get("/")
def home():
    return {"message": "welcome"}

# ----------- Ingest PDF or URL (form-data) -------------
@app.post("/ingest")
async def ingest(
    file: UploadFile = File(None),
    url: str = Form(None)
):
    text = ""
    source_name = ""
    source_type = ""

    # Case 1: PDF file provided
    if file is not None and getattr(file, "filename", ""):
        if not file.filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="Only PDF supported")
        # Save temp
        tmp_path = f"temp_{uuid.uuid4()}.pdf"
        try:
            with open(tmp_path, "wb") as f:
                f.write(await file.read())
            text = extract_text_from_pdf(tmp_path)
            if not text.strip():
                raise HTTPException(status_code=400, detail="No text extracted from PDF")
            source_name = file.filename
            source_type = "pdf"
        finally:
            # Ensure delete even if errors
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except PermissionError:
                    pass

    # Case 2: URL provided
    elif url is not None and url.strip():
        try:
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
            text = soup.get_text(separator=" ", strip=True)
            if not text.strip():
                raise HTTPException(status_code=400, detail="No text extracted from URL")
            source_name = url
            source_type = "url"
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to fetch URL: {str(e)}")

    else:
        raise HTTPException(status_code=400, detail="Either file or url must be provided (form-data)")

    # Store in Chroma
    file_id, chunks_added = ingest_text(text, source_name)

    return {
        "status": "ingested",
        "file_id": file_id,
        "source": source_name,
        "source_type": source_type,
        "chunks_added": chunks_added
    }

# ----------- Ask Question (RAG) -------------

@app.post("/ask")
def ask(req: AskRequest, file_id: str = Query(None, description="Optional file_id to filter context")):
    q = (req.question or "").strip()
    if not q:
        raise HTTPException(status_code=400, detail="Empty question")






# ----------- List all files -------------
@app.get("/files")
def list_files():
    try:
        results = collection.get(include=["metadatas"])
        files: Dict[str, str] = {}
        for meta in results.get("metadatas", []):
            if meta and meta.get("file_id") and meta.get("source"):
                files[meta["file_id"]] = meta["source"]
        return {
            "files": [{"file_id": fid, "filename": fname} for fid, fname in files.items()],
            "count": len(files)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ----------- Delete by file_id -------------
@app.delete("/delete")
def delete_file(file_id: str = Query(..., description="ID of the file to delete")):
    try:
        results = collection.get(where={"file_id": file_id})
        ids = results.get("ids", [])
        if not ids:
            raise HTTPException(status_code=404, detail="No documents found for this file_id")
        collection.delete(ids=ids)
        return {"status": "deleted", "file_id": file_id, "deleted_count": len(ids)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ----------- Reset Collection -------------
@app.delete("/reset")
def reset():
    try:
        reset_collection()
        return {"status": "success", "message": "Collection reset successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ----------- TTS (gTTS -> MP3) -------------
@app.post("/tts")
async def tts(text: str = Form(...)):
    t = (text or "").strip()
    if not t:
        raise HTTPException(status_code=400, detail="Text is empty")
    try:
        tts_obj = gTTS(t, lang="en")
        buf = io.BytesIO()
        tts_obj.write_to_fp(buf)
        buf.seek(0)
        return StreamingResponse(buf, media_type="audio/mpeg", headers={
            "Content-Disposition": 'inline; filename="tts.mp3"'
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TTS Error: {str(e)}")

# ----------- ASR (SpeechRecognition + FFmpeg/PyDub) -------------
@app.post("/asr")
async def asr(file: UploadFile = File(...)):
    """
    Accept any common audio (mp3/m4a/wav/ogg), convert to 16kHz mono WAV via FFmpeg,
    then transcribe with SpeechRecognition (Google Web Speech API).
    """
    # 1) Save original upload
    src_tmp = None
    wav_tmp = None
    try:
        suffix = os.path.splitext(file.filename or "")[1] or ".audio"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as src:
            data = await file.read()
            src.write(data)
            src_tmp = src.name

        # 2) Convert to 16kHz mono WAV using PyDub (FFmpeg must be in PATH)
        audio = AudioSegment.from_file(src_tmp)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as dst:
            wav_tmp = dst.name
        audio.set_channels(1).set_frame_rate(16000).export(wav_tmp, format="wav")

        # 3) SpeechRecognition transcription
        recognizer = sr.Recognizer()
        with sr.AudioFile(wav_tmp) as source:
            audio_data = recognizer.record(source)

        try:
            text = recognizer.recognize_google(audio_data, language="en-US")
        except sr.UnknownValueError:
            text = ""
        except sr.RequestError as e:
            raise HTTPException(status_code=502, detail=f"ASR provider error: {str(e)}")

        return {"transcript": text}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ASR Error: {str(e)}")
    finally:
        # 4) Cleanup temp files (Windows-safe)
        for p in [src_tmp, wav_tmp]:
            if p and os.path.exists(p):
                try:
                    os.remove(p)
                except PermissionError:
                    # fallback: schedule delete on exit
                    try:
                        os.replace(p, p + ".delete_me")
                    except Exception:
                        pass
