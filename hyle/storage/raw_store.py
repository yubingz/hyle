"""Hyle Layer: Raw text storage - zero-loss preservation of originals."""
import sqlite3, json, time
from typing import Optional
from pathlib import Path

class RawStore:
    """Zero-loss raw text storage for memories."""
    def __init__(self, db_path: str = "~/.hyle/hyle.db"):
        self.db_path = Path(db_path).expanduser()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        with self._conn() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS raw_memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL,
                timestamp REAL NOT NULL,
                metadata TEXT DEFAULT '{}',
                created_at TEXT DEFAULT (datetime('now')))""")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_raw_ts ON raw_memories(timestamp)")

    def _conn(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def store(self, content: str, metadata: Optional[dict] = None) -> int:
        ts = time.time()
        meta = json.dumps(metadata or {})
        with self._conn() as conn:
            cursor = conn.execute("INSERT INTO raw_memories (content, timestamp, metadata) VALUES (?, ?, ?)", (content, ts, meta))
            return cursor.lastrowid

    def get(self, memory_id: int) -> Optional[dict]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM raw_memories WHERE id = ?", (memory_id,)).fetchone()
            return dict(row) if row else None

    def get_batch(self, ids: list) -> list:
        if not ids: return []
        placeholders = ",".join("?" * len(ids))
        with self._conn() as conn:
            rows = conn.execute(f"SELECT * FROM raw_memories WHERE id IN ({placeholders})", ids).fetchall()
            return [dict(r) for r in rows]

    def search_text(self, query: str, limit: int = 20) -> list:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM raw_memories WHERE content LIKE ? ORDER BY timestamp DESC LIMIT ?", (f"%{query}%", limit)).fetchall()
            return [dict(r) for r in rows]

    def count(self) -> int:
        with self._conn() as conn:
            return conn.execute("SELECT COUNT(*) FROM raw_memories").fetchone()[0]
