import sqlite3
from typing import List, Optional, Dict, Any
from app.repositories.database import get_db_connection
from datetime import datetime, timezone

class SourceRepository:
    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
        return dict(row) if row else {}

    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        columns = ", ".join(data.keys())
        placeholders = ", ".join(["?"] * len(data))
        query = f"INSERT INTO sources ({columns}) VALUES ({placeholders})"
        
        cursor.execute(query, list(data.values()))
        conn.commit()
        conn.close()
        return data

    def get_by_id(self, source_id: str) -> Optional[Dict[str, Any]]:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM sources WHERE id = ?", (source_id,))
        row = cursor.fetchone()
        conn.close()
        return self._row_to_dict(row) if row else None

    def get_all(
        self,
        session_id: Optional[str] = None,
        scope: Optional[str] = None,
        source_family: Optional[str] = None,
        status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        query = "SELECT * FROM sources WHERE 1=1"
        params = []
        
        if session_id is not None:
            query += " AND session_id = ?"
            params.append(session_id)
        if scope is not None:
            query += " AND scope = ?"
            params.append(scope)
        if source_family is not None:
            query += " AND source_family = ?"
            params.append(source_family)
        if status is not None:
            query += " AND status = ?"
            params.append(status)
            
        query += " ORDER BY created_at DESC"
        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()
        return [self._row_to_dict(r) for r in rows]

    def update(self, source_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        data = data.copy()
        data["updated_at"] = datetime.now(timezone.utc).isoformat()
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        sets = ", ".join([f"{k} = ?" for k in data.keys()])
        query = f"UPDATE sources SET {sets} WHERE id = ?"
        params = list(data.values()) + [source_id]
        
        cursor.execute(query, params)
        conn.commit()
        conn.close()
        return self.get_by_id(source_id)

    def delete(self, source_id: str) -> bool:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM sources WHERE id = ?", (source_id,))
        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()
        return deleted

    def delete_by_session(self, session_id: str) -> int:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM sources WHERE session_id = ?", (session_id,))
        count = cursor.rowcount
        conn.commit()
        conn.close()
        return count
