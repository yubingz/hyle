"""Hyle database schema initialization."""
import sqlite3
from pathlib import Path

def init_db(db_path: str = "~/.hyle/hyle.db", force: bool = False):
    path = Path(db_path).expanduser()
    if path.exists() and not force: return
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS raw_memories (id INTEGER PRIMARY KEY AUTOINCREMENT, content TEXT NOT NULL, timestamp REAL NOT NULL, metadata TEXT DEFAULT '{}', created_at TEXT DEFAULT (datetime('now')));
        CREATE INDEX IF NOT EXISTS idx_raw_ts ON raw_memories(timestamp);
        CREATE TABLE IF NOT EXISTS index_nodes (id INTEGER PRIMARY KEY AUTOINCREMENT, raw_id INTEGER NOT NULL, summary TEXT, weight REAL DEFAULT 0.5, access_count INTEGER DEFAULT 0, last_accessed REAL, tags TEXT DEFAULT '[]', person_name TEXT, location TEXT, topic TEXT, time_unix INTEGER, emotion_score REAL DEFAULT 0.0, created_at TEXT DEFAULT (datetime('now')), FOREIGN KEY (raw_id) REFERENCES raw_memories(id));
        CREATE INDEX IF NOT EXISTS idx_node_raw ON index_nodes(raw_id);
        CREATE INDEX IF NOT EXISTS idx_node_person ON index_nodes(person_name);
        CREATE INDEX IF NOT EXISTS idx_node_topic ON index_nodes(topic);
        CREATE TABLE IF NOT EXISTS links (id INTEGER PRIMARY KEY AUTOINCREMENT, source_id INTEGER NOT NULL, target_id INTEGER NOT NULL, strength REAL DEFAULT 0.5, relation TEXT, created_at TEXT DEFAULT (datetime('now')), FOREIGN KEY (source_id) REFERENCES index_nodes(id), FOREIGN KEY (target_id) REFERENCES index_nodes(id));
        CREATE INDEX IF NOT EXISTS idx_link_src ON links(source_id);
        CREATE INDEX IF NOT EXISTS idx_link_tgt ON links(target_id);
        CREATE TABLE IF NOT EXISTS embeddings (node_id INTEGER PRIMARY KEY, vector BLOB NOT NULL, model_name TEXT NOT NULL, created_at TEXT DEFAULT (datetime('now')), FOREIGN KEY (node_id) REFERENCES index_nodes(id));
        CREATE TABLE IF NOT EXISTS review_schedules (memory_id INTEGER PRIMARY KEY, ease_factor REAL DEFAULT 2.5, interval INTEGER DEFAULT 1, repetitions INTEGER DEFAULT 0, next_review TEXT, last_quality INTEGER, created_at TEXT, updated_at TEXT);
    """)
    conn.commit()
    conn.close()
