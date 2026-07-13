import sqlite3
from typing import Optional, Dict, Any
from app.repositories.database import get_db_connection
from datetime import datetime, timezone

class JobRepository:
    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
        return dict(row) if row else {}

    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        columns = ", ".join(data.keys())
        placeholders = ", ".join(["?"] * len(data))
        query = f"INSERT INTO ingestion_jobs ({columns}) VALUES ({placeholders})"
        
        cursor.execute(query, list(data.values()))
        conn.commit()
        conn.close()
        return data

    def get_by_id(self, job_id: str) -> Optional[Dict[str, Any]]:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM ingestion_jobs WHERE id = ?", (job_id,))
        row = cursor.fetchone()
        conn.close()
        return self._row_to_dict(row) if row else None

    def update(self, job_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        data = data.copy()
        data["updated_at"] = datetime.now(timezone.utc).isoformat()
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        sets = ", ".join([f"{k} = ?" for k in data.keys()])
        query = f"UPDATE ingestion_jobs SET {sets} WHERE id = ?"
        params = list(data.values()) + [job_id]
        
        cursor.execute(query, params)
        conn.commit()
        conn.close()
        return self.get_by_id(job_id)

    def delete_by_session(self, session_id: str) -> int:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM ingestion_jobs WHERE session_id = ?", (session_id,))
        count = cursor.rowcount
        conn.commit()
        conn.close()
        return count
