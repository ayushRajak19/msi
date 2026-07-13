# Whalexy AI Service (`whalexy-ai-service`)

A complete, standalone AI-powered knowledge-base service designed for **Whalexy**. This service provides a document-based RAG (Retrieval-Augmented Generation) chatbot to help users understand company policies, dashboard navigation, and integrations (such as Meta Business Portfolios, Meta Apps, and WhatsApp Cloud APIs).

It is built as a separate service that will be integrated with the main Laravel application later via internal HTTP APIs.

---

## Technical Architecture

The service leverages a modern, production-grade Python stack:
- **Framework**: [FastAPI](https://fastapi.tiangolo.com/) for high-performance HTTP APIs.
- **RAG Engine**: [LlamaIndex](https://www.llamaindex.ai/) for document ingestion, chunking, vector indexing, and retrieval.
- **Vector Database**: [Qdrant](https://qdrant.tech/) (running locally or in-memory) for semantic search.
- **Relational Storage**: [SQLite](https://www.sqlite.org/) (configured in high-concurrency **WAL mode**) to store ingestion jobs and source metadata.
- **LLM Provider**: [Groq](https://groq.com/) using the `llama3-8b-8192` model.
- **Embeddings**: [Hugging Face](https://huggingface.co/) via local sentence-transformers (default: `paraphrase-multilingual-MiniLM-L12-v2`).
- **Test UI**: [Streamlit](https://streamlit.io/) for manual testing and chat verification.

---

## Security & Protection Features

1. **Internal API Authentication**:
   All endpoints (except healthcheck) require the `X-Internal-API-Key` HTTP header. This header is validated using constant-time comparison (`secrets.compare_digest`) against a configured secret.

2. **SSRF (Server-Side Request Forgery) Protection**:
   When indexing web documentation pages, the service:
   - Validates hostname syntax and restricts targets to allowed domains only (`developers.facebook.com`, `whalexy.com`, `www.whalexy.com`).
   - Resolves IPs and blocks loopback, private, multicast, link-local, and broadcast addresses (e.g., `127.0.0.1`, `10.0.0.0/8`, `192.168.0.0/16`).
   - Manually intercepts HTTP redirects in a loop, running the IP validation checks on every redirect target before making the request.

3. **Rate-Limit & Error Resilience**:
   The Groq LLM client is wrapped with exponential backoff retries using the `tenacity` library to automatically handle transient network drops (5xx) and API rate limits (429).

---

## Directory Structure

```text
whalexy-ai-service/
├── app/
│   ├── api/
│   │   ├── routes/          # API endpoints (health, jobs, knowledge, chat)
│   │   └── dependencies.py  # FastAPI dependencies (auth)
│   ├── core/
│   │   ├── config.py        # Pydantic Settings
│   │   ├── exceptions.py    # Custom exceptions & handlers
│   │   ├── logging.py       # Pydantic logging with PI/Token Masking
│   │   └── security.py      # Secret comparison functions
│   ├── ingestion/
│   │   ├── cleaner.py       # Document text normalization
│   │   ├── chunker.py       # Sentence splitter wrapping LlamaIndex
│   │   ├── pdf_loader.py    # PyPDF content extraction & safety check
│   │   ├── url_loader.py    # Safe SSRF HTML retriever & parser
│   │   └── pipeline.py      # Background worker orchestrating parsing & embeddings
│   ├── prompts/
│   │   └── documentation_assistant.py # Base RAG prompts
│   ├── repositories/
│   │   ├── database.py      # SQLite session & WAL mode setup
│   │   ├── job_repository.py
│   │   └── source_repository.py
│   ├── retrieval/
│   │   ├── query_engine.py  # DocumentationQueryEngine assembling LLM response
│   │   └── source_aware_retriever.py # Merges Whalexy & Meta collections separately
│   ├── schemas/             # Pydantic models for request/response serialization
│   │   ├── chat.py
│   │   ├── common.py
│   │   ├── job.py
│   │   └── knowledge.py
│   ├── services/
│   │   ├── embedding_service.py # Singleton sentence-transformers embedding wrapper
│   │   ├── groq_service.py      # Resilient Groq LLM wrapper with tenacity retries
│   │   ├── qdrant_service.py    # Vector upserts, deletions, and scroll previews
│   │   └── source_service.py    # DB & Vector cleanup logic
│   └── main.py              # Application lifecycle hooks & middleware
├── data/                    # Local DB storage
├── test_ui/
│   └── streamlit_app.py     # Streamlit Chat Dashboard
├── tests/                   # Pytest suite with isolated SQLite/Qdrant in-memory fixtures
├── requirements.in          # Production dependencies
├── requirements-dev.in      # Development & Test tools
├── requirements.lock.txt    # Generated lock file
├── .env.example
└── README.md
```

---

## Setup & Ingestion

### Prerequisites
- Python 3.12 (standard virtual environment setup).
- A **Groq API Key** (register at [Groq Console](https://console.groq.com/)).

### Installation

1. Clone the repository and navigate to the directory:
   ```powershell
   cd whalexy-ai-service
   ```

2. Create a virtual environment and activate it:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install dependencies from lock file:
   ```powershell
   pip install -r requirements.lock.txt
   ```

4. Create your `.env` configuration file:
   ```powershell
   copy .env.example .env
   ```
   Open the `.env` file and configure your `GROQ_API_KEY` and `INTERNAL_API_KEY`.

---

## Configuration (`.env`)

| Key | Default | Description |
| :--- | :--- | :--- |
| `APP_ENV` | `development` | Environment name (`development`, `testing`, `production`) |
| `INTERNAL_API_KEY` | `whalexy-internal-testing-key-123` | Authorized key for `X-Internal-API-Key` |
| `GROQ_API_KEY` | (Required) | API Key to call Groq models |
| `GROQ_MODEL` | `llama3-8b-8192` | Model name used for RAG generation |
| `SQLITE_DATABASE_PATH` | `./data/whalexy_ai.db` | Target path for relational jobs database |
| `QDRANT_MODE` | `local` | Qdrant client connection mode (`local` or `memory`) |
| `QDRANT_LOCAL_PATH` | `./data/qdrant` | Directory where local Qdrant indices are saved |

---

## Running the Application

### 1. Start the FastAPI API Service
Run the Uvicorn development server:
```powershell
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
The interactive Swagger API documentation will be available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

### 2. Start the Streamlit Dashboard UI
Run the Streamlit app to manually test uploading and chatting:
```powershell
.\.venv\Scripts\streamlit.exe run test_ui/streamlit_app.py --server.port 8501
```
Open [http://localhost:8501](http://localhost:8501) in your browser. The UI offers:
- Configuration pane (setting the Internal API Key).
- Document ingestion panel (uploading PDFs or submitting Whalexy/Meta URLs).
- Ingestion job status table with real-time progress steps.
- Active documents listing with preview capabilities and delete options.
- Clean session button to clear Qdrant vectors and SQLite records.
- Conversational chat area displaying RAG sources, query execution speed, and token usages.

---

## API Endpoints Reference

All endpoints (excluding `/health`) require the header:
`X-Internal-API-Key: <your-configured-key>`

### 1. Health Checks
- **GET** `/health`
  Returns status of the SQLite database connection, Qdrant indices, and Groq configuration.

### 2. Knowledge Ingestion
- **POST** `/v1/knowledge/pdf`
  Multipart upload a PDF document.
  Parameters: `title`, `category`, `language`, `session_id`, `scope` (default: `"testing"`).
  Returns: `source_id`, `job_id`, `status`.

- **POST** `/v1/knowledge/url`
  Submit a web URL for scraping and indexing.
  Body: `{ "url": "...", "title": "...", "category": "...", "language": "en", "session_id": "...", "scope": "testing" }`

- **GET** `/v1/knowledge/sources`
  List active indexed documents.
  Filters: `session_id`, `scope`, `source_family`, `status`.

- **GET** `/v1/knowledge/sources/{source_id}/preview`
  Scrolls Qdrant to return the first 500 characters of the indexed document content.

- **DELETE** `/v1/knowledge/sources/{source_id}`
  Deletes vectors matching the `source_id` in Qdrant and marks the source status as `DELETED` in SQLite.

- **POST** `/v1/knowledge/sources/{source_id}/reindex`
  Re-triggers background ingestion job for an existing source.

- **DELETE** `/v1/test/sessions/{session_id}`
  Cleans up all database records and vectors for a given testing session.

### 3. Ingestion Jobs
- **GET** `/v1/jobs/{job_id}`
  Returns the current progress percentage, state (`PENDING`, `RUNNING`, `COMPLETED`, `FAILED`), and processing logs of the ingestion worker.

### 4. RAG Chat
- **POST** `/v1/chat`
  Queries the database.
  Body: `{ "question": "How do I configure WhatsApp Cloud API?", "session_id": "session-123", "scope": "testing", "language": "en" }`
  Response format:
  ```json
  {
    "answer": "...",
    "language": "en",
    "has_sufficient_context": true,
    "sources": [
      {
        "source_id": "...",
        "source_family": "meta",
        "title": "WhatsApp Cloud API Setup Guide",
        "page_number": null,
        "section": "Configuration Steps",
        "source_url": "https://developers.facebook.com/docs/whatsapp/cloud-api",
        "excerpt": "..."
      }
    ]
  }
  ```

---

## Testing

The test suite runs against in-memory SQLite and Qdrant clients, ensuring absolute isolation (no side-effects to disk or local docker services) and sub-second execution speeds.

Run the tests using `pytest`:
```powershell
.\.venv\Scripts\pytest.exe
```
Output:
```text
======================= 20 passed, 1 warning in 3.22s ========================
```
