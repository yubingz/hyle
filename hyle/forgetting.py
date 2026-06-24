"""Hyle Forgetting Layer: Adaptive memory lifecycle management.

Two modes:
- SM-2 spaced repetition (review scheduling)
- Rate-distortion decay (distortion = f(access, time, connections))

Lifecycle: ACTIVE -> SLEEP -> ARCHIVE -> DELETE
"""
import math
import time
import sqlite3
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Dict, Any
from pathlib import Path


class MemoryState(Enum):
    ACTIVE = "active"
    SLEEP = "sleep"
    ARCHIVE = "archive"
    DELETE = "delete"


@dataclass
class ForgettingConfig:
    # Rate-distortion thresholds
    sleep_threshold: float = 0.3
    archive_threshold: float = 0.6
    delete_threshold: float = 0.9
    # Time decay
    time_decay_rate: float = 0.02
    # Access half-life (days)
    access_half_life: float = 14.0
    # Weights for composite distortion
    access_weight: float = 0.35
    time_weight: float = 0.40
    connection_weight: float = 0.25


class AdaptiveForgetting:
    """Evaluate memory lifecycle based on distortion score."""

    def __init__(self, db_path: str = "~/.hyle/hyle.db", config: ForgettingConfig = None):
        self.db_path = str(Path(db_path).expanduser())
        self.config = config or ForgettingConfig()
        self._init_db()

    def _init_db(self):
        with self._conn() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS review_schedules (
                memory_id INTEGER PRIMARY KEY,
                ease_factor REAL DEFAULT 2.5,
                interval INTEGER DEFAULT 1,
                repetitions INTEGER DEFAULT 0,
                next_review TEXT,
                last_quality INTEGER,
                created_at TEXT,
                updated_at TEXT)""")

    def _conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def evaluate(self, node_id: int) -> Dict[str, Any]:
        """Evaluate a single node's lifecycle state."""
        conn = self._conn()
        try:
            node = conn.execute(
                "SELECT id, access_count, last_accessed, emotion_score, weight, time_unix FROM index_nodes WHERE id = ?",
                (node_id,)
            ).fetchone()
            if not node:
                return {"state": "UNKNOWN", "distortion": 1.0}

            # Access distortion
            access_count = node["access_count"] or 0
            last_accessed = node["last_accessed"]
            if last_accessed and last_accessed > 0:
                days_since = (time.time() - last_accessed) / 86400.0
                access_decay = math.pow(0.5, days_since / self.config.access_half_life)
                access_factor = 1.0 + (math.log1p(access_count) / 20.0)
                access_distortion = min(1.0, access_decay / access_factor)
            else:
                access_distortion = 0.5

            # Time distortion
            time_unix = node["time_unix"] or 0
            if time_unix > 0:
                days_old = (time.time() - time_unix) / 86400.0
                time_distortion = 1.0 - math.exp(-self.config.time_decay_rate * max(0, days_old))
            else:
                time_distortion = 0.0

            # Emotion modulation
            emotion = node["emotion_score"] or 0.0
            time_distortion *= (1.0 - emotion * 0.3)

            # Connection distortion
            link_count = conn.execute(
                "SELECT COUNT(*) FROM links WHERE source_id = ? OR target_id = ?",
                (node_id, node_id)
            ).fetchone()[0]
            conn_strength = node["weight"] or 0.5
            connection_distortion = (1.0 - conn_strength) * max(0.2, 1.0 - link_count * 0.1)

            # Composite
            total_w = self.config.access_weight + self.config.time_weight + self.config.connection_weight
            distortion = (
                self.config.access_weight * access_distortion +
                self.config.time_weight * time_distortion +
                self.config.connection_weight * connection_distortion
            ) / total_w

            # Determine state
            if distortion >= self.config.delete_threshold:
                state = MemoryState.DELETE
            elif distortion >= self.config.archive_threshold:
                state = MemoryState.ARCHIVE
            elif distortion >= self.config.sleep_threshold:
                state = MemoryState.SLEEP
            else:
                state = MemoryState.ACTIVE

            return {
                "node_id": node_id,
                "state": state.value,
                "distortion": distortion,
                "access_distortion": access_distortion,
                "time_distortion": time_distortion,
                "connection_distortion": connection_distortion,
            }
        finally:
            conn.close()

    def batch_evaluate(self, node_ids: list = None) -> list:
        """Evaluate multiple nodes. If node_ids is None, evaluate all."""
        conn = self._conn()
        try:
            if node_ids is None:
                rows = conn.execute("SELECT id FROM index_nodes").fetchall()
                node_ids = [r["id"] for r in rows]
            return [self.evaluate(nid) for nid in node_ids]
        finally:
            conn.close()

    def sm2_review(self, node_id: int, quality: int) -> Dict[str, Any]:
        """SM-2 spaced repetition: quality 0-5, update review schedule."""
        conn = self._conn()
        try:
            row = conn.execute(
                "SELECT * FROM review_schedules WHERE memory_id = ?", (node_id,)
            ).fetchone()

            if row:
                ease = row["ease_factor"]
                interval = row["interval"]
                reps = row["repetitions"]
            else:
                ease, interval, reps = 2.5, 1, 0

            # SM-2 algorithm
            if quality >= 3:
                if reps == 0:
                    interval = 1
                elif reps == 1:
                    interval = 6
                else:
                    interval = int(interval * ease)
                reps += 1
            else:
                reps = 0
                interval = 1

            ease = max(1.3, ease + 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))

            # Calculate next review date
            import datetime
            next_review = (datetime.datetime.now() + datetime.timedelta(days=interval)).isoformat()

            conn.execute("""
                INSERT OR REPLACE INTO review_schedules (memory_id, ease_factor, interval, repetitions, next_review, last_quality, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
            """, (node_id, ease, interval, reps, next_review, quality))

            conn.commit()
            return {"node_id": node_id, "interval_days": interval, "ease_factor": ease, "repetitions": reps, "next_review": next_review}
        finally:
            conn.close()

    def get_due_reviews(self) -> list:
        """Get nodes due for review."""
        conn = self._conn()
        try:
            rows = conn.execute(
                "SELECT memory_id FROM review_schedules WHERE next_review <= datetime('now') ORDER BY next_review"
            ).fetchall()
            return [r["memory_id"] for r in rows]
        finally:
            conn.close()
