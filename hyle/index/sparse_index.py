"""Morphe Layer: Sparse index nodes pointing to raw memories."""
import sqlite3, json, time
from typing import Optional
from pathlib import Path

class SparseIndex:
    def __init__(self, db_path: str = "~/.hyle/hyle.db"):
        self.db_path = Path(db_path).expanduser()
        self._init_db()

    def _init_db(self):
        with self._conn() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS index_nodes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                raw_id INTEGER NOT NULL, summary TEXT,
                weight REAL DEFAULT 0.5, access_count INTEGER DEFAULT 0,
                last_accessed REAL, tags TEXT DEFAULT '[]',
                person_name TEXT, location TEXT, topic TEXT,
                time_unix INTEGER, emotion_score REAL DEFAULT 0.0,
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (raw_id) REFERENCES raw_memories(id))""")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_node_raw ON index_nodes(raw_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_node_person ON index_nodes(person_name)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_node_topic ON index_nodes(topic)")

    def _conn(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def create_node(self, raw_id: int, summary: str = "", person_name: str = None,
                    location: str = None, topic: str = None, tags: list = None,
                    emotion_score: float = 0.0) -> int:
        ts = int(time.time())
        tags_json = json.dumps(tags or [])
        with self._conn() as conn:
            cursor = conn.execute("""INSERT INTO index_nodes
                (raw_id, summary, person_name, location, topic, tags, time_unix, emotion_score)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (raw_id, summary, person_name, location, topic, tags_json, ts, emotion_score))
            return cursor.lastrowid

    def lookup_by_person(self, name: str, limit: int = 20) -> list:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM index_nodes WHERE person_name LIKE ? ORDER BY time_unix DESC LIMIT ?", (f"%{name}%", limit)).fetchall()
            return [dict(r) for r in rows]

    def lookup_by_topic(self, topic: str, limit: int = 20) -> list:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM index_nodes WHERE topic LIKE ? ORDER BY time_unix DESC LIMIT ?", (f"%{topic}%", limit)).fetchall()
            return [dict(r) for r in rows]

    def touch(self, node_id: int):
        with self._conn() as conn:
            conn.execute("UPDATE index_nodes SET access_count = access_count + 1, last_accessed = ? WHERE id = ?", (time.time(), node_id))
