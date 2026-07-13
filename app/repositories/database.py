import sqlite3
from pathlib import Path
from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("database")

def get_db_connection() -> sqlite3.Connection:
    settings = get_settings()
    db_path = settings.sqlite_db_path
    db_path.parent.mkdir(parents=True, exist_ok=True)
    
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn

def init_db() -> None:
    logger.info("Initializing database schemas...")
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sources (
        id TEXT PRIMARY KEY,
        session_id TEXT NOT NULL,
        scope TEXT NOT NULL,
        source_family TEXT NOT NULL,
        source_type TEXT NOT NULL,
        title TEXT NOT NULL,
        category TEXT NOT NULL,
        language TEXT NOT NULL,
        file_name TEXT,
        file_path TEXT,
        source_url TEXT,
        content_hash TEXT,
        status TEXT NOT NULL,
        chunks_created INTEGER DEFAULT 0,
        error_message TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        indexed_at TEXT
    );
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ingestion_jobs (
        id TEXT PRIMARY KEY,
        source_id TEXT NOT NULL,
        session_id TEXT NOT NULL,
        job_type TEXT NOT NULL,
        status TEXT NOT NULL,
        current_step TEXT NOT NULL,
        progress_percentage REAL DEFAULT 0.0,
        chunks_created INTEGER DEFAULT 0,
        error_message TEXT,
        created_at TEXT NOT NULL,
        started_at TEXT,
        completed_at TEXT,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (source_id) REFERENCES sources (id) ON DELETE CASCADE
    );
    """)
    
    conn.commit()
    conn.close()
    logger.info("Database schemas initialized.")
