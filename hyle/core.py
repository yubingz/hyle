"""HyleMemory - Main API that orchestrates all layers."""
from hyle.storage.raw_store import RawStore
from hyle.index.sparse_index import SparseIndex
from hyle.recall.link_graph import LinkGraph
from hyle.recall.chain_recall import ChainRecall
from hyle.semantic.vector_search import VectorSearch
from hyle.novelty import KnowledgeBoundaryDetector
from hyle.affective import analyze_emotion, EmotionData
from hyle.forgetting import AdaptiveForgetting, MemoryState
from hyle.persona import PersonaProfile
from hyle.consciousness import ConsciousnessAnalyzer
from hyle.narrative import NarrativeIntelligence
from hyle.schema import init_db


class HyleMemory:
    """Four-layer memory: Hyle + Morphe + Syndesmos + Noesis.
    
    v0.2.0 adds: affective weights, adaptive forgetting,
    OCEAN persona, consciousness analysis, narrative intelligence.
    """

    def __init__(self, db_path: str = "~/.hyle/hyle.db",
                 embedding_model: str = "all-MiniLM-L6-v2",
                 enable_embedding: bool = True):
        init_db(db_path)
        self.db_path = db_path
        self.raw = RawStore(db_path)
        self.index = SparseIndex(db_path)
        self.links = LinkGraph(db_path)
        self.chain = ChainRecall(self.links, self.index, self.raw)
        self._embedding_enabled = enable_embedding
        self._semantic = None
        if enable_embedding:
            try:
                self._semantic = VectorSearch(db_path, embedding_model)
            except ImportError:
                self._embedding_enabled = False
        self.novelty = KnowledgeBoundaryDetector()
        # v0.2.0 modules
        self.forgetting = AdaptiveForgetting(db_path)
        self.persona = PersonaProfile(db_path)
        self.consciousness = ConsciousnessAnalyzer(db_path)
        self.narrative = NarrativeIntelligence(db_path, self._semantic)

    def store(self, content: str, person: str = None, topic: str = None,
              location: str = None, tags: list = None,
              emotion_score: float = None, valence: float = None,
              arousal: float = None,
              create_embedding: bool = True) -> int:
        """Store a memory with optional emotion metadata.
        
        If valence/arousal not provided, auto-analyze from text.
        """
        # Auto-detect emotion if not provided
        if emotion_score is None or valence is None or arousal is None:
            emo = analyze_emotion(content)
            if emotion_score is None:
                emotion_score = emo.arousal
            if valence is None:
                valence = emo.valence
            if arousal is None:
                arousal = emo.arousal

        raw_id = self.raw.store(content)
        node_id = self.index.create_node(
            raw_id=raw_id, summary=content[:100],
            person_name=person, location=location,
            topic=topic, tags=tags, emotion_score=emotion_score
        )
        if create_embedding and self._embedding_enabled and self._semantic:
            try:
                self._semantic.add_embedding(node_id, content)
            except Exception:
                pass
        return node_id

    def recall(self, query: str, top_k: int = 10, time_range: tuple = None) -> list:
        results = []
        if self._semantic and self._embedding_enabled:
            try:
                scored = self._semantic.search(query, top_k)
                if scored:
                    node_ids = [nid for nid, _ in scored]
                    score_map = {nid: s for nid, s in scored}
                    nodes = self._get_nodes_with_raw(node_ids)
                    for n in nodes:
                        n["score"] = score_map.get(n["node_id"], 0)
                        n["source"] = "semantic"
                    results.extend(nodes)
            except Exception:
                pass
        if not results:
            raw_results = self.raw.search_text(query, top_k)
            for r in raw_results:
                results.append({
                    "raw": r["content"], "score": 0.5,
                    "source": "keyword", "raw_id": r["id"]
                })
        return results[:top_k]

    def recall_chain(self, node_id: int, max_hops: int = 3, decay: float = 0.7) -> list:
        return self.chain.recall(node_id, max_hops, decay)

    def link(self, source_id: int, target_id: int,
             strength: float = 0.5, relation: str = None) -> int:
        return self.links.add_link(source_id, target_id, strength, relation)

    # --- v0.2.0: Affective ---

    def get_emotion(self, text: str) -> dict:
        """Analyze emotion of given text."""
        emo = analyze_emotion(text)
        return {
            "valence": emo.valence,
            "arousal": emo.arousal,
            "category": emo.category.value,
            "decay_modifier": emo.decay_modifier,
            "arousal_modulator": emo.arousal_modulator,
        }

    # --- v0.2.0: Forgetting ---

    def evaluate_lifecycle(self, node_id: int) -> dict:
        """Evaluate a memory's lifecycle state (ACTIVE/SLEEP/ARCHIVE/DELETE)."""
        return self.forgetting.evaluate(node_id)

    def review(self, node_id: int, quality: int) -> dict:
        """SM-2 spaced repetition review. Quality 0-5."""
        return self.forgetting.sm2_review(node_id, quality)

    def due_reviews(self) -> list:
        """Get node IDs due for SM-2 review."""
        return self.forgetting.get_due_reviews()

    # --- v0.2.0: Persona ---

    def get_persona(self) -> dict:
        """Get current OCEAN personality snapshot."""
        return self.persona.get_current().to_dict()

    def update_persona(self, limit: int = 200) -> dict:
        """Distill persona from stored memories."""
        import sqlite3
        from pathlib import Path
        conn = sqlite3.connect(str(Path(self.db_path).expanduser()))
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT content FROM raw_memories ORDER BY timestamp DESC LIMIT ?", (limit,)
        ).fetchall()
        conn.close()
        texts = [r["content"] for r in rows if r["content"]]
        if not texts:
            return self.get_persona()
        snap = self.persona.update_from_texts(texts)
        return snap.to_dict()

    # --- v0.2.0: Consciousness ---

    def analyze_consciousness(self, limit: int = 500) -> dict:
        """Run consciousness analysis on stored memories."""
        profile = self.consciousness.analyze(limit)
        return {
            "values": [{"dim": v.dimension, "score": v.score, "evidence": v.evidence_count} for v in profile.values],
            "behavior_patterns": [{"name": p.name, "freq": p.frequency, "conf": p.confidence} for p in profile.behavior_patterns],
            "decision_style": profile.decision_style,
            "top_keywords": profile.top_keywords[:10],
            "total_analyzed": profile.total_memories_analyzed,
        }

    def consciousness_report(self, limit: int = 500) -> str:
        """Generate readable consciousness report."""
        profile = self.consciousness.analyze(limit)
        return self.consciousness.generate_report(profile)

    # --- v0.2.0: Narrative ---

    def narrate(self, query: str, seed_node_ids: list = None, top_k: int = 5) -> dict:
        """Generate narrative from fragmented memories."""
        result = self.narrative.narrate(query, seed_node_ids, top_k)
        return {
            "segments": [
                {
                    "content": s.inferred_content or s.content,
                    "timestamp": s.timestamp,
                    "score": s.combined_score,
                    "inferred": s.is_inferred,
                }
                for s in result.segments
            ],
            "warnings": [{"type": w.warning_type, "msg": w.message, "severity": w.severity} for w in result.warnings],
            "narrative_text": self.narrative.to_text(result),
            "stats": {
                "seed_count": result.seed_count,
                "activated_count": result.activated_count,
                "time_ms": result.generation_time_ms,
            },
        }

    # --- Internal ---

    def _get_nodes_with_raw(self, node_ids: list) -> list:
        if not node_ids:
            return []
        conn = self.index._conn()
        nodes_raw = conn.execute(
            f"SELECT * FROM index_nodes WHERE id IN ({','.join(str(i) for i in node_ids)})"
        ).fetchall()
        raw_ids = [dict(n)["raw_id"] for n in nodes_raw]
        raws = {r["id"]: r for r in self.raw.get_batch(raw_ids)}
        results = []
        for n in nodes_raw:
            n = dict(n)
            raw = raws.get(n["raw_id"])
            results.append({
                "node_id": n["id"], "summary": n.get("summary", ""),
                "raw": raw["content"] if raw else "",
                "person": n.get("person_name"), "topic": n.get("topic"),
                "time": n.get("time_unix"),
            })
        return results

    def stats(self) -> dict:
        return {
            "raw_memories": self.raw.count(),
            "embedding_enabled": self._embedding_enabled,
        }
