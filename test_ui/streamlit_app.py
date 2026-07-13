import streamlit as st
import requests
import uuid
import time
import os
from pathlib import Path
from dotenv import load_dotenv

# Load settings from .env file
load_dotenv()

# Configure Page
st.set_page_config(
    page_title="Whalexy RAG Testing Lab",
    layout="wide",
    initial_sidebar_state="expanded"
)


# Get settings from env with fallback defaults
app_host = os.getenv("APP_HOST", "127.0.0.1")
app_port = os.getenv("APP_PORT", "8000")
API_URL = f"http://{app_host}:{app_port}"
internal_api_key = os.getenv("INTERNAL_API_KEY", "whalexy-internal-testing-key-123")

HEADERS = {
    "X-Internal-API-Key": internal_api_key
}


# Session Management
if "session_uuid" not in st.session_state:
    st.session_state.session_uuid = str(uuid.uuid4())
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "job_progress" not in st.session_state:
    st.session_state.job_progress = {}

# Custom CSS for Premium Look
st.markdown("""
<style>
    /* Main Dark Theme enhancements */
    .stApp {
        background-color: #0e1117;
        color: #e0e2e8;
    }
    
    /* Headers */
    h1, h2, h3 {
        color: #4f8bf9 !important;
        font-family: 'Outfit', 'Inter', sans-serif;
    }
    
    /* Glassmorphism containers */
    .glass-card {
        background: rgba(255, 255, 255, 0.03);
        border-radius: 12px;
        padding: 20px;
        border: 1px solid rgba(255, 255, 255, 0.05);
        margin-bottom: 20px;
    }
    
    /* Source card styles */
    .source-card {
        background: rgba(79, 139, 249, 0.08);
        border-left: 4px solid #4f8bf9;
        padding: 12px;
        border-radius: 4px;
        margin-top: 8px;
        margin-bottom: 8px;
    }
    
    .source-title {
        font-weight: bold;
        color: #ffffff;
    }
    
    .source-meta {
        font-size: 0.85em;
        color: #a3a8b4;
        margin-top: 4px;
    }
    
    .source-excerpt {
        font-size: 0.9em;
        color: #d1d4dc;
        font-style: italic;
        background: rgba(0,0,0,0.15);
        padding: 8px;
        border-radius: 4px;
        margin-top: 6px;
    }
</style>
""", unsafe_allow_html=True)

# Sidebar: Health & session info
with st.sidebar:
    st.title("🛡️ Admin Panel")
    st.markdown(f"**Session ID:**\n`{st.session_state.session_uuid}`")
    
    st.markdown("---")
    
    # 1. SERVICE STATUS
    st.subheader("📡 Service Status")
    try:
        res = requests.get(f"{API_URL}/health", timeout=3)
        if res.status_code == 200:
            health = res.json()
            st.success("FastAPI: Online")
            
            if health.get("qdrant") == "connected":
                st.success("Qdrant: Connected")
            else:
                st.error("Qdrant: Offline")
                
            if health.get("database") == "connected":
                st.success("SQLite: Connected")
            else:
                st.error("SQLite: Offline")
                
            if health.get("groq_configured"):
                st.success("Groq Model: Active")
            else:
                st.warning("Groq API: Not Configured")
        else:
            st.error("FastAPI: Status Error")
    except Exception as e:
        st.error("FastAPI: Offline / Connection Error")
        
    st.markdown("---")
    
    # 6. CLEAR TEST SESSION
    st.subheader("🧹 Session Cleanup")
    confirm = st.checkbox("Confirm deletion")
    if st.button("Clear Test Session", disabled=not confirm):
        with st.spinner("Clearing vectors and records..."):
            try:
                res = requests.delete(f"{API_URL}/v1/test/sessions/{st.session_state.session_uuid}", headers=HEADERS)
                if res.status_code == 200:
                    st.success("Session erased!")
                    # Regenerate session state
                    st.session_state.session_uuid = str(uuid.uuid4())
                    st.session_state.chat_history = []
                    st.session_state.job_progress = {}
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error("Deletion failed.")
            except Exception as e:
                st.error(f"Error connecting to FastAPI: {str(e)}")

# Header
st.title("🐋 Whalexy RAG Testing Lab")
st.markdown("Upload Whalexy guides (PDF) or Meta developer endpoints (URL) and test semantic documentation responses.")

# Tabs
tab_chat, tab_upload, tab_sources = st.tabs(["💬 Interactive Chat", "📤 Ingest Knowledge", "📚 Manage Sources"])

# TAB 1: INTERACTIVE CHAT
with tab_chat:
    st.subheader("Ask the Documentation Assistant")
    
    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])
                    
    # Chat Input
    query = st.chat_input("Ask anything about your documentation...")
    if query:
        # Display user message
        st.session_state.chat_history.append({"role": "user", "content": query})
        with st.chat_message("user"):
            st.write(query)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    # Build last 5 turns for history context
                    recent_history = [
                        {"role": m["role"], "content": m["content"]}
                        for m in st.session_state.chat_history[-11:-1]  # last 5 Q&A pairs = 10 messages
                        if m["role"] in ("user", "assistant")
                    ]

                    payload = {
                        "question": query,
                        "language": "en",
                        "session_id": st.session_state.session_uuid,
                        "scope": "testing",
                        "history": recent_history
                    }
                    res = requests.post(f"{API_URL}/v1/chat", json=payload, headers=HEADERS)

                    if res.status_code == 200:
                        data = res.json()
                        answer = data["answer"]
                        sources = data.get("sources", [])

                        st.write(answer)

                        # Store answer + sources quietly (sources NOT rendered in chat)
                        st.session_state.chat_history.append({
                            "role": "assistant",
                            "content": answer,
                            "sources": sources  # kept for potential future use
                        })
                    else:
                        err_msg = "An error occurred."
                        try:
                            err_msg = res.json()["error"]["message"]
                        except:
                            pass
                        st.error(f"Error: {err_msg}")
                except Exception as e:
                    st.error(f"Failed to connect to AI Service: {str(e)}")

# TAB 2: INGEST KNOWLEDGE
with tab_upload:
    col1, col2 = st.columns(2)
    
    # 2. UPLOAD WHALEXY DOCUMENT
    with col1:
        st.markdown('<div class="glass-card">', unsafe_allow_html=True)
        st.subheader("📚 Index Whalexy Document")
        pdf_file = st.file_uploader("Choose a PDF or DOCX file", type=["pdf", "docx"])
        pdf_title = st.text_input("Document Title", placeholder="e.g., WhatsApp Setup Guide")
        pdf_category = st.text_input("Category", placeholder="e.g., whatsapp_connection")
        pdf_lang = st.selectbox("Language", ["en", "es", "pt"], key="pdf_lang")
        
        if st.button("Index Document"):
            if not pdf_file or not pdf_title or not pdf_category:
                st.error("Please fill in all document fields.")
            else:
                with st.spinner("Uploading file..."):
                    try:
                        mime_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document" if pdf_file.name.lower().endswith(".docx") else "application/pdf"
                        files = {"file": (pdf_file.name, pdf_file.getvalue(), mime_type)}
                        data = {
                            "title": pdf_title,
                            "category": pdf_category,
                            "language": pdf_lang,
                            "session_id": st.session_state.session_uuid,
                            "scope": "testing"
                        }
                        res = requests.post(f"{API_URL}/v1/knowledge/pdf", files=files, data=data, headers=HEADERS)
                        
                        if res.status_code == 202:
                            job = res.json()
                            st.session_state.job_progress[job["job_id"]] = {
                                "title": pdf_title,
                                "type": "docx" if pdf_file.name.lower().endswith(".docx") else "pdf",
                                "status": "PENDING",
                                "progress": 0.0
                            }
                            st.info(f"Document uploaded successfully! Ingestion job: `{job['job_id']}`")
                        else:
                            st.error(f"Upload failed: {res.json()['error']['message']}")
                    except Exception as e:
                        st.error(f"Error connecting to service: {str(e)}")
        st.markdown('</div>', unsafe_allow_html=True)


    # 3. ADD META DOCUMENTATION URL
    with col2:
        st.markdown('<div class="glass-card">', unsafe_allow_html=True)
        st.subheader("🔗 Index Approved Meta URL")
        url_input = st.text_input("Meta URL", placeholder="https://developers.facebook.com/docs/whatsapp/cloud-api")
        url_title = st.text_input("Page Title", placeholder="e.g., WhatsApp Cloud API Docs")
        url_category = st.text_input("Category", placeholder="e.g., meta_setup", key="url_cat")
        url_lang = st.selectbox("Language", ["en", "es", "pt"], key="url_lang")
        
        if st.button("Index URL"):
            if not url_input or not url_title or not url_category:
                st.error("Please fill in all URL fields.")
            else:
                with st.spinner("Submitting URL..."):
                    try:
                        payload = {
                            "url": url_input,
                            "title": url_title,
                            "category": url_category,
                            "language": url_lang,
                            "session_id": st.session_state.session_uuid,
                            "scope": "testing"
                        }
                        res = requests.post(f"{API_URL}/v1/knowledge/url", json=payload, headers=HEADERS)
                        
                        if res.status_code == 202:
                            job = res.json()
                            st.session_state.job_progress[job["job_id"]] = {
                                "title": url_title,
                                "type": "url",
                                "status": "PENDING",
                                "progress": 0.0
                            }
                            st.info(f"URL submitted! Ingestion job: `{job['job_id']}`")
                        else:
                            st.error(f"Submission failed: {res.json()['error']['message']}")
                    except Exception as e:
                        st.error(f"Error connecting to service: {str(e)}")
        st.markdown('</div>', unsafe_allow_html=True)

    # Ingestion Job Tracker UI
    if st.session_state.job_progress:
        st.markdown("---")
        st.subheader("⏳ Active Ingestion Jobs")
        
        for jid, job_info in list(st.session_state.job_progress.items()):
            if job_info["status"] in ("COMPLETED", "FAILED"):
                continue
                
            try:
                res = requests.get(f"{API_URL}/v1/jobs/{jid}", headers=HEADERS)
                if res.status_code == 200:
                    status_data = res.json()
                    status = status_data["status"]
                    progress = status_data["progress_percentage"] / 100.0
                    step = status_data["current_step"]
                    chunks = status_data["chunks_created"]
                    
                    st.session_state.job_progress[jid]["status"] = status
                    st.session_state.job_progress[jid]["progress"] = progress
                    
                    st.markdown(f"**Job for: {job_info['title']}** (Type: `{job_info['type']}`)")
                    st.progress(progress)
                    st.caption(f"Status: `{status}` | Step: *{step}* | Chunks Created: `{chunks}`")
                    
                    if status == "COMPLETED":
                        st.success(f"Ingestion completed! `{chunks}` chunks indexed successfully.")
                    elif status == "FAILED":
                        st.error(f"Ingestion failed: {status_data.get('error_message')}")
                else:
                    st.caption("Job status not available.")
            except Exception as e:
                st.caption(f"Failed to fetch job updates: {str(e)}")
                
        if st.button("Refresh Jobs Panel"):
            st.rerun()

# TAB 3: MANAGE SOURCES
with tab_sources:
    st.subheader("📚 Session Knowledge Sources")
    
    # Refresh button
    if st.button("Refresh Sources Grid"):
        st.rerun()
        
    # Fetch sources list
    try:
        res = requests.get(
            f"{API_URL}/v1/knowledge/sources", 
            params={"session_id": st.session_state.session_uuid, "scope": "testing"}, 
            headers=HEADERS
        )
        if res.status_code == 200:
            sources = res.json()
            if not sources:
                st.info("No sources indexed in the current session.")
            else:
                for src in sources:
                    col_t, col_f, col_tp, col_s, col_c, col_a = st.columns([3, 1.5, 1, 1, 1, 3])
                    
                    with col_t:
                        st.markdown(f"**{src['title']}**")
                        if src.get("source_url"):
                            st.caption(f"URL: {src['source_url']}")
                        elif src.get("file_name"):
                            st.caption(f"File: {src['file_name']}")
                            
                    with col_f:
                        st.markdown(f"`{src['source_family']}`")
                        
                    with col_tp:
                        st.markdown(f"`{src['source_type']}`")
                        
                    with col_s:
                        if src["status"] == "COMPLETED":
                            st.success("COMPLETED")
                        elif src["status"] == "FAILED":
                            st.error("FAILED")
                        else:
                            st.warning(src["status"])
                            
                    with col_c:
                        st.markdown(f"{src['chunks_created']}")
                        
                    with col_a:
                        src_id = src["id"]
                        
                        # Action group
                        col_prev, col_re, col_del = st.columns(3)
                        
                        with col_prev:
                            if st.button("Preview", key=f"prev_{src_id}"):
                                try:
                                    prev_res = requests.get(f"{API_URL}/v1/knowledge/sources/{src_id}/preview", headers=HEADERS)
                                    if prev_res.status_code == 200:
                                        prev_data = prev_res.json()
                                        st.session_state.preview_content = prev_data["preview_text"]
                                        st.session_state.preview_title = prev_data["title"]
                                    else:
                                        st.error("Failed to load preview.")
                                except Exception as e:
                                    st.error(str(e))
                                    
                        with col_re:
                            if st.button("Re-index", key=f"re_{src_id}"):
                                try:
                                    re_res = requests.post(f"{API_URL}/v1/knowledge/sources/{src_id}/reindex", headers=HEADERS)
                                    if re_res.status_code == 202:
                                        job = re_res.json()
                                        st.session_state.job_progress[job["job_id"]] = {
                                            "title": src["title"],
                                            "type": src["source_type"],
                                            "status": "PENDING",
                                            "progress": 0.0
                                        }
                                        st.success("Re-indexing started!")
                                        time.sleep(0.5)
                                        st.rerun()
                                    else:
                                        st.error("Re-index failed.")
                                except Exception as e:
                                    st.error(str(e))
                                    
                        with col_del:
                            if st.button("Delete", key=f"del_{src_id}"):
                                try:
                                    del_res = requests.delete(f"{API_URL}/v1/knowledge/sources/{src_id}", headers=HEADERS)
                                    if del_res.status_code == 200:
                                        st.success("Source deleted!")
                                        time.sleep(0.5)
                                        st.rerun()
                                    else:
                                        st.error("Delete failed.")
                                except Exception as e:
                                    st.error(str(e))
                    st.markdown("---")
        else:
            st.error("Failed to retrieve session sources.")
    except Exception as e:
        st.error(f"Error connecting to service: {str(e)}")

# Display Preview modal if populated
if "preview_content" in st.session_state and "preview_title" in st.session_state:
    st.markdown("---")
    st.subheader(f"🔍 Content Preview: {st.session_state.preview_title}")
    st.text_area("Preview text (first 500 chars):", st.session_state.preview_content, height=180, disabled=True)
    if st.button("Close Preview"):
        del st.session_state.preview_content
        del st.session_state.preview_title
        st.rerun()
