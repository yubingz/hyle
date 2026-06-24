"""Hyle Narrative Layer: Five-step narrative generation from fragmented memories.

Pipeline: Cue Activation -> Pattern Completion -> Constraint Satisfaction
        -> Linearization -> Metacognitive Monitoring
"""
import sqlite3
import time as _time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable
from pathlib import Path


@dataclass
class MemoryCue:
    node_id: int
    content: str
    timestamp: Optional[str] = None
    activation: float = 1.0
    source: str = "direct"  # direct, semantic, temporal, link


@dataclass
class NarrativeSegment:
    node_id: int
    content: str
    timestamp: Optional[str] = None
    relevance: float = 0.0
    coherence: float = 0.0
    combined_score: float = 0.0
    is_inferred: bool = False
    inferred_content: Optional[str] = None
    order_index: int = 0


@dataclass
class NarrativeWarning:
    warning_type: str
    message: str
    severity: str = "info"


@dataclass
class NarrativeResult:
    segments: List[NarrativeSegment]
    warnings: List[NarrativeWarning]
    query: str
    seed_count: int = 0
    activated_count: int = 0
    generation_time_ms: float = 0.0


class NarrativeIntelligence:
    """Generate coherent narratives from fragmented memories."""

    def __init__(self, db_path: str = "~/.hyle/hyle.db", embedding_search=None):
        self.db_path = str(Path(db_path).expanduser())
        self._embedding_search = embedding_search

    def _conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def narrate(self, query: str, seed_node_ids: List[int] = None, top_k: int = 5) -> NarrativeResult:
        """Full five-step narrative pipeline."""
        start = _time.time()

        # Step 1: Cue Activation
        cues = self._activate_cues(query, seed_node_ids)

        # Step 2: Pattern Completion (fill temporal gaps with inferences)
        completed = self._complete_patterns(cues, query)

        # Step 3: Constraint Satisfaction (score and rank)
        scored = self._satisfy_constraints(completed, query)

        # Step 4: Linearization (temporal ordering)
        linearized = self._linearize(scored, top_k)

        # Step 5: Metacognitive Monitoring (quality check)
        warnings = self._monitor(linearized)

        elapsed = (_time.time() - start) * 1000

        return NarrativeResult(
            segments=linearized,
            warnings=warnings,
            query=query,
            seed_count=len(seed_node_ids or []),
            activated_count=len(cues),
            generation_time_ms=elapsed,
        )

    def _activate_cues(self, query: str, seed_ids: List[int] = None) -> List[MemoryCue]:
        """Step 1: Activate relevant memory cues."""
        cues = []
        conn = self._conn()
        try:
            # Direct seeds
            if seed_ids:
                placeholders = ",".join("?" * len(seed_ids))
                rows = conn.execute(
                    f"SELECT n.id, n.summary, n.time_unix, r.content FROM index_nodes n "
                    f"JOIN raw_memories r ON n.raw_id = r.id WHERE n.id IN ({placeholders})",
                    seed_ids
                ).fetchall()
                for r in rows:
                    ts = datetime.fromtimestamp(r["time_unix"]).isoformat() if r["time_unix"] else None
                    cues.append(MemoryCue(r["id"], r["content"], ts, 1.0, "direct"))

            # Semantic search (if available)
            if self._embedding_search:
                try:
                    sem_results = self._embedding_search.search(query, top_k=10)
                    for nid, score in sem_results:
                        if not any(c.node_id == nid for c in cues):
                            row = conn.execute(
                                "SELECT n.id, n.summary, n.time_unix, r.content FROM index_nodes n "
                                "JOIN raw_memories r ON n.raw_id = r.id WHERE n.id = ?", (nid,)
                            ).fetchone()
                            if row:
                                ts = datetime.fromtimestamp(row["time_unix"]).isoformat() if row["time_unix"] else None
                                cues.append(MemoryCue(row["id"], row["content"], ts, score, "semantic"))
                except Exception:
                    pass

            # Link-based activation from seeds
            if seed_ids:
                for sid in seed_ids:
                    rows = conn.execute(
                        "SELECT target_id, strength FROM links WHERE source_id = ? "
                        "UNION SELECT source_id, strength FROM links WHERE target_id = ?",
                        (sid, sid)
                    ).fetchall()
                    for r in rows:
                        nid = r[0]
                        if not any(c.node_id == nid for c in cues):
                            node = conn.execute(
                                "SELECT n.id, n.summary, n.time_unix, r.content FROM index_nodes n "
                                "JOIN raw_memories r ON n.raw_id = r.id WHERE n.id = ?", (nid,)
                            ).fetchone()
                            if node:
                                ts = datetime.fromtimestamp(node["time_unix"]).isoformat() if node["time_unix"] else None
                                cues.append(MemoryCue(node["id"], node["content"], ts, r["strength"] * 0.7, "link"))
        finally:
            conn.close()

        return cues

    def _complete_patterns(self, cues: List[MemoryCue], query: str) -> List[MemoryCue]:
        """Step 2: Fill temporal gaps with inferred cues."""
        if len(cues) < 2:
            return cues

        # Sort by timestamp
        sorted_cues = sorted(
            [c for c in cues if c.timestamp],
            key=lambda c: c.timestamp
        )

        # Find gaps > 1 day
        for i in range(len(sorted_cues) - 1):
            try:
                t1 = datetime.fromisoformat(sorted_cues[i].timestamp)
                t2 = datetime.fromisoformat(sorted_cues[i + 1].timestamp)
                gap_hours = (t2 - t1).total_seconds() / 3600
                if gap_hours > 24:
                    # Add inferred cue
                    mid_time = t1 + (t2 - t1) / 2
                    cues.append(MemoryCue(
                        node_id=-1 - i,
                        content=f"[未记录时段: 约{gap_hours:.0f}小时间隔]",
                        timestamp=mid_time.isoformat(),
                        activation=0.3,
                        source="inference",
                    ))
            except (ValueError, TypeError):
                pass

        return cues

    def _satisfy_constraints(self, cues: List[MemoryCue], query: str) -> List[NarrativeSegment]:
        """Step 3: Score segments by relevance, recency, coherence."""
        query_words = set(query.lower().split())
        segments = []

        for cue in cues:
            # Relevance
            content_words = set(cue.content.lower().split())
            overlap = len(query_words & content_words)
            relevance = min(overlap / max(len(query_words), 1), 1.0)
            if cue.source == "direct":
                relevance = max(relevance, 0.5)
            elif cue.source == "semantic":
                relevance = max(relevance, cue.activation * 0.4)

            # Recency
            recency = 0.5
            if cue.timestamp:
                try:
                    age_hours = (datetime.now() - datetime.fromisoformat(cue.timestamp)).total_seconds() / 3600
                    import math
                    recency = math.exp(-0.693 * age_hours / 24)
                except:
                    pass

            # Coherence (simplified: based on activation)
            coherence = min(cue.activation, 1.0)

            combined = 0.4 * relevance + 0.3 * recency + 0.3 * coherence

            is_inferred = cue.source == "inference"
            segments.append(NarrativeSegment(
                node_id=cue.node_id,
                content=cue.content,
                timestamp=cue.timestamp,
                relevance=relevance,
                coherence=coherence,
                combined_score=combined,
                is_inferred=is_inferred,
                inferred_content=cue.content if is_inferred else None,
            ))

        segments.sort(key=lambda s: s.combined_score, reverse=True)
        return segments

    def _linearize(self, segments: List[NarrativeSegment], top_k: int) -> List[NarrativeSegment]:
        """Step 4: Sort selected segments chronologically."""
        selected = segments[:top_k]
        selected.sort(key=lambda s: s.timestamp or "")
        for i, seg in enumerate(selected):
            seg.order_index = i
        return selected

    def _monitor(self, segments: List[NarrativeSegment]) -> List[NarrativeWarning]:
        """Step 5: Quality checks and warnings."""
        warnings = []

        # Temporal gaps
        for i in range(len(segments) - 1):
            s1, s2 = segments[i], segments[i + 1]
            if s1.timestamp and s2.timestamp:
                try:
                    gap = (datetime.fromisoformat(s2.timestamp) - datetime.fromisoformat(s1.timestamp)).total_seconds() / 3600
                    if gap > 72:
                        warnings.append(NarrativeWarning("temporal_gap", f"Gap of {gap/24:.1f} days", "warning"))
                except:
                    pass

        # Low confidence inferences
        for seg in segments:
            if seg.is_inferred:
                warnings.append(NarrativeWarning("inference", f"Inferred: {seg.inferred_content[:50]}...", "info"))

        return warnings

    def to_text(self, result: NarrativeResult) -> str:
        """Convert result to readable narrative text."""
        lines = []
        for seg in result.segments:
            prefix = "[推断] " if seg.is_inferred else ""
            ts = seg.timestamp[:10] if seg.timestamp else "未知时间"
            lines.append(f"{prefix}[{ts}] {seg.inferred_content or seg.content}")
        return "\n".join(lines)
