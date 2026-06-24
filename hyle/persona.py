"""Hyle Persona Layer: OCEAN five-factor personality distillation.

Distills personality dimensions from stored memories.
OCEAN: Openness, Conscientiousness, Extraversion, Agreeableness, Neuroticism.
"""
import json
import sqlite3
import re
from datetime import datetime
from typing import Dict, List, Optional
from pathlib import Path
from dataclasses import dataclass


OCEAN_DIMS = ["openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism"]

# Keyword maps for each dimension
_DIM_KEYWORDS = {
    "openness": {"创新", "探索", "尝试", "新颖", "独特", "突破", "创造", "innovation", "explore", "creative", "novel"},
    "conscientiousness": {"严谨", "细致", "计划", "认真", "规范", "准时", "careful", "planned", "organized", "diligent"},
    "extraversion": {"社交", "分享", "讨论", "合作", "热情", "主动", "social", "share", "discuss", "active"},
    "agreeableness": {"帮助", "理解", "关心", "包容", "温和", "支持", "help", "understand", "support", "kind"},
    "neuroticism": {"焦虑", "担心", "紧张", "不安", "压力", "恐惧", "anxious", "worried", "stressed", "nervous"},
}


@dataclass
class PersonaSnapshot:
    openness: float = 0.5
    conscientiousness: float = 0.5
    extraversion: float = 0.5
    agreeableness: float = 0.5
    neuroticism: float = 0.5
    confidence: float = 0.5
    sample_count: int = 0

    def to_dict(self) -> dict:
        return {k: getattr(self, k) for k in OCEAN_DIMS + ["confidence", "sample_count"]}


class PersonaProfile:
    """OCEAN personality distilled from memory content."""

    def __init__(self, db_path: str = "~/.hyle/hyle.db"):
        self.db_path = str(Path(db_path).expanduser())
        self._init_table()

    def _conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_table(self):
        with self._conn() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS persona_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ocean_json TEXT NOT NULL,
                confidence REAL DEFAULT 0.5,
                sample_count INTEGER DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now')))""")

    def get_current(self) -> PersonaSnapshot:
        """Get latest persona snapshot."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM persona_snapshots ORDER BY id DESC LIMIT 1"
            ).fetchone()
        if not row:
            return PersonaSnapshot()
        try:
            d = json.loads(row["ocean_json"])
        except (json.JSONDecodeError, TypeError):
            d = {}
        return PersonaSnapshot(
            openness=d.get("openness", 0.5),
            conscientiousness=d.get("conscientiousness", 0.5),
            extraversion=d.get("extraversion", 0.5),
            agreeableness=d.get("agreeableness", 0.5),
            neuroticism=d.get("neuroticism", 0.5),
            confidence=row["confidence"] or 0.5,
            sample_count=row["sample_count"] or 0,
        )

    def update_from_texts(self, texts: List[str], learning_rate: float = 0.05) -> PersonaSnapshot:
        """Distill persona from memory texts, blending with current snapshot."""
        current = self.get_current()

        # Count keyword hits per dimension
        dim_scores = {dim: 0.0 for dim in OCEAN_DIMS}
        dim_counts = {dim: 0 for dim in OCEAN_DIMS}

        for text in texts:
            t = text.lower()
            for dim, keywords in _DIM_KEYWORDS.items():
                hits = sum(1 for kw in keywords if kw in t)
                if hits > 0:
                    dim_scores[dim] += min(1.0, hits / 3.0)
                    dim_counts[dim] += 1

        # Normalize
        n = len(texts) or 1
        for dim in OCEAN_DIMS:
            if dim_counts[dim] > 0:
                # Evidence-based score
                evidence_score = dim_scores[dim] / dim_counts[dim]
                # Blend: 95% current + 5% new evidence
                current_val = getattr(current, dim)
                new_val = current_val * (1 - learning_rate) + evidence_score * learning_rate
                setattr(current, dim, max(0.1, min(0.9, new_val)))

        current.sample_count = (current.sample_count or 0) + len(texts)
        current.confidence = min(1.0, 0.3 + current.sample_count * 0.01)

        # Save
        self._save(current)
        return current

    def _save(self, snapshot: PersonaSnapshot):
        ocean_json = json.dumps({dim: getattr(snapshot, dim) for dim in OCEAN_DIMS})
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO persona_snapshots (ocean_json, confidence, sample_count) VALUES (?, ?, ?)",
                (ocean_json, snapshot.confidence, snapshot.sample_count),
            )

    def get_history(self, limit: int = 10) -> list:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM persona_snapshots ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        result = []
        for r in rows:
            try:
                d = json.loads(r["ocean_json"])
            except:
                d = {}
            result.append({"scores": d, "confidence": r["confidence"], "created_at": r["created_at"]})
        return result
