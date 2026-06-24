"""Syndesmos Layer: Lightweight link graph for chain recall."""
import sqlite3
from pathlib import Path

class LinkGraph:
    def __init__(self, db_path: str = "~/.hyle/hyle.db"):
        self.db_path = Path(db_path).expanduser()
        self._init_db()

    def _init_db(self):
        with self._conn() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS links (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id INTEGER NOT NULL, target_id INTEGER NOT NULL,
                strength REAL DEFAULT 0.5, relation TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (source_id) REFERENCES index_nodes(id),
                FOREIGN KEY (target_id) REFERENCES index_nodes(id))""")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_link_src ON links(source_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_link_tgt ON links(target_id)")

    def _conn(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def add_link(self, source_id: int, target_id: int, strength: float = 0.5, relation: str = None) -> int:
        with self._conn() as conn:
            cursor = conn.execute("INSERT INTO links (source_id, target_id, strength, relation) VALUES (?, ?, ?, ?)", (source_id, target_id, strength, relation))
            return cursor.lastrowid

    def get_neighbors(self, node_id: int, min_strength: float = 0.0) -> list:
        with self._conn() as conn:
            fwd = conn.execute("SELECT target_id as neighbor_id, strength, relation FROM links WHERE source_id = ? AND strength >= ?", (node_id, min_strength)).fetchall()
            rev = conn.execute("SELECT source_id as neighbor_id, strength, relation FROM links WHERE target_id = ? AND strength >= ?", (node_id, min_strength)).fetchall()
            return [dict(r) for r in fwd + rev]

    def bfs_traverse(self, start_id: int, max_hops: int = 3, decay: float = 0.7, min_strength: float = 0.1) -> list:
        visited = {start_id: 1.0}
        frontier = [(start_id, 1.0)]
        for hop in range(max_hops):
            next_frontier = []
            for node_id, score in frontier:
                for n in self.get_neighbors(node_id, min_strength):
                    nid = n["neighbor_id"]
                    new_score = score * decay * n["strength"]
                    if nid not in visited or new_score > visited.get(nid, 0):
                        visited[nid] = max(visited.get(nid, 0), new_score)
                        next_frontier.append((nid, new_score))
            frontier = next_frontier
            if not frontier: break
        visited.pop(start_id, None)
        return sorted(visited.items(), key=lambda x: -x[1])
