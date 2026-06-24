"""Noesis Layer: Embedding-based semantic search."""
import sqlite3
import numpy as np
from pathlib import Path

try:
    from sentence_transformers import SentenceTransformer
    HAS_EMBEDDING = True
except ImportError:
    HAS_EMBEDDING = False

class VectorSearch:
    def __init__(self, db_path: str = "~/.hyle/hyle.db", model_name: str = "all-MiniLM-L6-v2"):
        self.db_path = Path(db_path).expanduser()
        self.model_name = model_name
        self._model = None
        self._init_db()

    @property
    def model(self):
        if self._model is None:
            if not HAS_EMBEDDING:
                raise ImportError("sentence-transformers not installed. pip install hyle[semantic]")
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def _init_db(self):
        with self._conn() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS embeddings (
                node_id INTEGER PRIMARY KEY, vector BLOB NOT NULL,
                model_name TEXT NOT NULL, created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (node_id) REFERENCES index_nodes(id))""")

    def _conn(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _encode(self, text: str) -> bytes:
        vec = self.model.encode(text, normalize_embeddings=True)
        return vec.astype(np.float32).tobytes()

    def add_embedding(self, node_id: int, text: str):
        vec_bytes = self._encode(text)
        with self._conn() as conn:
            conn.execute("INSERT OR REPLACE INTO embeddings (node_id, vector, model_name) VALUES (?, ?, ?)", (node_id, vec_bytes, self.model_name))

    def search(self, query: str, top_k: int = 10) -> list:
        query_vec = self.model.encode(query, normalize_embeddings=True)
        with self._conn() as conn:
            rows = conn.execute("SELECT node_id, vector FROM embeddings").fetchall()
        if not rows: return []
        scores = []
        for row in rows:
            stored_vec = np.frombuffer(row["vector"], dtype=np.float32)
            sim = float(np.dot(query_vec, stored_vec))
            scores.append((row["node_id"], sim))
        scores.sort(key=lambda x: -x[1])
        return scores[:top_k]
