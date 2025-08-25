import streamlit as st
import requests
import io
from streamlit_mic_recorder import mic_recorder

API_URL = "http://127.0.0.1:8000"

st.set_page_config(page_title="RAG + ASR + TTS", layout="wide", page_icon="🤖")

# =========================
# Sidebar - Manage Files
# =========================
st.sidebar.title("🗂️ Manage Knowledge Base")

if st.sidebar.button("📋 List Files"):
    resp = requests.get(f"{API_URL}/files")
    if resp.ok:
        st.sidebar.json(resp.json())
    else:
        st.sidebar.error("Failed to list files.")

if st.sidebar.button("🗑️ Reset Database"):
    resp = requests.delete(f"{API_URL}/reset")
    if resp.ok:
        st.sidebar.success(resp.json())
    else:
        st.sidebar.error("Failed to reset database.")

# =========================
# Sidebar - PDF Selection
# =========================
st.sidebar.subheader("Select PDF for Q&A")

files_resp = requests.get(f"{API_URL}/files")
file_options = {}
if files_resp.ok:
    data = files_resp.json().get("files", [])
    file_options = {f["filename"]: f["file_id"] for f in data}

selected_file_id = None
if file_options:
    selected_file = st.sidebar.selectbox("Choose PDF", list(file_options.keys()))
    selected_file_id = file_options[selected_file]
else:
    st.sidebar.info("No PDFs available. Upload one first.")

# =========================
# Chat history
# =========================
if "messages" not in st.session_state:
    st.session_state.messages = []

st.title("🤖 RAG Chatbot (Text + Voice)")

# Display chat history
for idx, msg in enumerate(st.session_state.messages):
    with st.chat_message(msg["role"]):
        if msg["role"] == "assistant":
            col1, col2 = st.columns([8, 1])
            with col1:
                st.markdown(msg["content"])
            with col2:
                if st.button("🔊", key=f"tts_btn_{idx}"):
                    if msg.get("audio"):
                        st.audio(io.BytesIO(msg["audio"]), format="audio/mp3", autoplay=True)
        else:
            st.markdown(msg["content"])

# =========================
# CSS Styling
# =========================
st.markdown("""
    <style>
    .icon-btn {
        background-color: #4CAF50;
        border: none;
        color: white;
        padding: 12px 16px;
        text-align: center;
        font-size: 20px;
        border-radius: 50%;
        cursor: pointer;
    }
    </style>
""", unsafe_allow_html=True)

# =========================
# Input Controls
# =========================
st.markdown("---")
col1, col2, col3, col4 = st.columns([6, 1, 1, 1])

with col1:
    user_input = st.chat_input("Type your question here...")

with col2:
    if st.button("📂", key="upload_btn", help="Upload a PDF"):
        st.session_state.show_pdf_upload = not st.session_state.get("show_pdf_upload", False)

    uploaded_file = None
    if st.session_state.get("show_pdf_upload", False):
        uploaded_file = st.file_uploader("Upload PDF", type=["pdf"], label_visibility="collapsed")

with col3:
    if st.button("🔗", key="url_btn", help="Add a URL"):
        st.session_state.show_url_input = not st.session_state.get("show_url_input", False)

    url_input = None
    if st.session_state.get("show_url_input", False):
        url_input = st.text_input("Paste a URL", placeholder="https://example.com")

with col4:
    mic_data = mic_recorder(start_prompt="🎤", stop_prompt="🛑", key="voice_input")

# =========================
# File Upload Handling
# =========================
if uploaded_file:
    files = {"file": (uploaded_file.name, uploaded_file, "application/pdf")}
    resp = requests.post(f"{API_URL}/ingest", files=files)
    if resp.ok:
        st.success("✅ File ingested successfully")
    else:
        st.error("❌ Failed to ingest file")

# =========================
# URL Ingest Handling
# =========================
if url_input:
    resp = requests.post(f"{API_URL}/ingest", data={"url": url_input})
    if resp.ok:
        st.success("✅ URL ingested successfully")
    else:
        st.error("❌ Failed to ingest URL")

# =========================
# Answer Processing
# =========================
def process_answer_response(q_resp):
    st.sidebar.subheader("DEBUG Response")
    st.sidebar.write(q_resp.status_code, q_resp.text)  # DEBUGGING PURPOSE

    if q_resp.status_code == 404:
        st.session_state.messages.append({"role": "assistant", "content": "❌ No relevant answer found in this PDF."})
    elif q_resp.ok:
        answer = q_resp.json().get("answer", "")
        tts_resp = requests.post(f"{API_URL}/tts", data={"text": answer})
        audio_bytes = tts_resp.content if tts_resp.status_code == 200 else None
        st.session_state.messages.append({"role": "assistant", "content": answer, "audio": audio_bytes})
    else:
        st.session_state.messages.append({"role": "assistant", "content": f"⚠️ Error: {q_resp.text}"})

# =========================
# Voice Input Handling
# =========================
if mic_data and "text" in mic_data:
    transcript = mic_data["text"]
    if transcript:
        st.session_state.messages.append({"role": "user", "content": transcript})
        q_resp = requests.post(f"{API_URL}/ask", json={"question": transcript}, params={"file_id": selected_file_id})
        process_answer_response(q_resp)
        st.rerun()

# =========================
# Text Input Handling
# =========================
if user_input:
    st.session_state.messages.append({"role": "user", "content": user_input})
    q_resp = requests.post(f"{API_URL}/ask", json={"question": user_input}, params={"file_id": selected_file_id})
    process_answer_response(q_resp)
    st.rerun()


# =========================
# Sidebar - Delete Selected File
# =========================
if selected_file_id:
    if st.sidebar.button("🗑️ Delete Selected File"):
        del_resp = requests.delete(f"{API_URL}/delete", params={"file_id": selected_file_id})
        if del_resp.ok:
            st.sidebar.success("File deleted successfully!")
            st.rerun()
        else:
            st.sidebar.error(f"Failed to delete file: {del_resp.text}")
