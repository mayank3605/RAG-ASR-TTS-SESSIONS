import streamlit as st
import requests
import io
from urllib.parse import quote
from streamlit_mic_recorder import mic_recorder

API_URL = "http://127.0.0.1:8000"

st.set_page_config(page_title="RAG + ASR + TTS (multi-user)", layout="wide", page_icon="🤖")

# --- Session Setup ---
if "session_id" not in st.session_state:
    try:
        resp = requests.post(f"{API_URL}/create_session")
        resp.raise_for_status()
        st.session_state.session_id = resp.json().get("session_id")
    except Exception as e:
        st.error(f"❌ Failed to create session: {e}")
        st.stop()

session_id = st.session_state.session_id

# --- State Initialization ---
for key in ["file_ingested", "url_ingested", "messages"]:
    if key not in st.session_state:
        st.session_state[key] = False if key != "messages" else []

# --- Sidebar ---
st.sidebar.title("🗂️ Session Files")
st.sidebar.write(f"**Session ID:** `{session_id}`")

# List files
if st.sidebar.button("🔄 Refresh Files"):
    try:
        resp = requests.get(f"{API_URL}/files", params={"session_id": session_id})
        if resp.status_code == 200:
            st.session_state.files = resp.json().get("files", [])
            st.sidebar.success(f"{len(st.session_state.files)} files loaded")
        else:
            st.sidebar.error(f"⚠️ Error fetching files: {resp.status_code} {resp.text}")
    except Exception as e:
        st.sidebar.error(f"⚠️ Error fetching files: {e}")

files = st.session_state.get("files", [])
file_options = {f["file_name"]: f["file_id"] for f in files} if files else {}
selected_file_id = None
if file_options:
    selected_file = st.sidebar.selectbox("Select file", list(file_options.keys()))
    selected_file_id = file_options[selected_file]

# Reset DB
if st.sidebar.button("🧹 Reset DB"):
    try:
        resp = requests.delete(f"{API_URL}/reset")
        if resp.status_code == 200:
            st.session_state.file_ingested = False
            st.session_state.url_ingested = False
            st.session_state.messages = []
            st.sidebar.success("✅ Database reset successfully")
        else:
            st.sidebar.error(f"⚠️ Reset failed: {resp.status_code}")
    except Exception as e:
        st.sidebar.error(f"⚠️ Reset failed: {e}")

# Delete File
if selected_file_id and st.sidebar.button("🗑️ Delete selected file"):
    try:
        params = {"session_id": session_id, "file_id": quote(selected_file_id, safe="")}
        resp = requests.delete(f"{API_URL}/delete", params=params)
        if resp.status_code == 200:
            st.sidebar.success(f"✅ Deleted file: {selected_file}")
            st.rerun()
        else:
            st.sidebar.error(f"⚠️ Delete failed: {resp.status_code}")
    except Exception as e:
        st.sidebar.error(f"⚠️ Delete failed: {e}")

# --- Chat Area ---
st.title("🤖 Multiuser RAG Chatbot")

for idx, msg in enumerate(st.session_state.messages):
    with st.chat_message(msg["role"]):
        if msg["role"] == "assistant":
            col1, col2 = st.columns([8, 1])
            with col1:
                st.markdown(msg["content"])
            with col2:
                if st.button("🔊", key=f"tts_btn_{idx}"):
                    try:
                        tts_resp = requests.post(f"{API_URL}/tts", data={"text": msg["content"]})
                        if tts_resp.status_code == 200:
                            st.audio(io.BytesIO(tts_resp.content), format="audio/mp3")
                        else:
                            st.error(f"TTS failed: {tts_resp.status_code}")
                    except Exception as e:
                        st.error(f"TTS failed: {e}")
        else:
            st.markdown(msg["content"])

st.markdown("---")

col1, col2, col3, col4 = st.columns([6, 1, 1, 1])
with col1:
    user_input = st.chat_input("Type your question here...")
with col2:
    uploaded_file = st.file_uploader("Upload PDF", type=["pdf"], key="uploader")
with col3:
    url_input = st.text_input("Paste URL", placeholder="https://...", key="url_input")
with col4:
    mic_data = mic_recorder(start_prompt="🎤", stop_prompt="🛑", key="mic")

# --- Ingestion ---
if uploaded_file:
    with st.spinner("📂 Uploading & ingesting PDF..."):
        try:
            files = {"file": (uploaded_file.name, uploaded_file, "application/pdf")}
            resp = requests.post(f"{API_URL}/ingest", files=files, data={"session_id": session_id})
            resp.raise_for_status()
            st.success(f"✅ PDF ingested: {uploaded_file.name}")
            
            # Refresh file list automatically after upload
            resp_files = requests.get(f"{API_URL}/files", params={"session_id": session_id})
            if resp_files.status_code == 200:
                st.session_state.files = resp_files.json().get("files", [])
        except Exception as e:
            st.error(f"❌ Failed to ingest PDF: {e}")


if url_input:
    with st.spinner("🌐 Fetching & ingesting URL..."):
        try:
            resp = requests.post(f"{API_URL}/ingest", data={"session_id": session_id, "url": url_input})
            resp.raise_for_status()
            st.success(f"✅ URL ingested: {url_input}")
            
            # Refresh file list automatically
            resp_files = requests.get(f"{API_URL}/files", params={"session_id": session_id})
            if resp_files.status_code == 200:
                st.session_state.files = resp_files.json().get("files", [])
        except Exception as e:
            st.error(f"❌ Failed to ingest URL: {e}")

# --- Answer Processing ---
def process_answer(resp):
    if resp.status_code == 404:
        st.session_state.messages.append({"role": "assistant", "content": "❌ No relevant answer found"})
    elif resp.status_code == 500:
        st.session_state.messages.append({"role": "assistant", "content": "⚠️ Internal Server Error (500)"})
    elif resp.status_code == 200:
        ans = resp.json().get("answer", "")
        st.session_state.messages.append({"role": "assistant", "content": ans})
    else:
        st.session_state.messages.append({"role": "assistant", "content": f"⚠️ Unexpected error: {resp.status_code} {resp.text}"})

# --- Handle Mic Input ---
if mic_data and "text" in mic_data:
    q = mic_data["text"]
    if q:
        st.session_state.messages.append({"role": "user", "content": q})
        params = {"session_id": session_id}
        if selected_file_id:
            params["file_id"] = selected_file_id
        try:
            resp = requests.post(f"{API_URL}/ask", json={"question": q}, params=params)
            process_answer(resp)
        except Exception as e:
            st.session_state.messages.append({"role": "assistant", "content": f"⚠️ Error: {e}"})
        st.rerun()

# --- Handle Text Input ---
if user_input:
    st.session_state.messages.append({"role": "user", "content": user_input})
    params = {"session_id": session_id}
    if selected_file_id:
        params["file_id"] = selected_file_id
    try:
        resp = requests.post(f"{API_URL}/ask", json={"question": user_input}, params=params)
        process_answer(resp)
    except Exception as e:
        st.session_state.messages.append({"role": "assistant", "content": f"⚠️ Error: {e}"})
    st.rerun()
