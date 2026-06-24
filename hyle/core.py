"""HyleMemory - Main API that orchestrates all four layers."""
from hyle.storage.raw_store import RawStore
from hyle.index.sparse_index import SparseIndex
from hyle.recall.link_graph import LinkGraph
from hyle.recall.chain_recall import ChainRecall
from hyle.semantic.vector_search import VectorSearch
from hyle.novelty import KnowledgeBoundaryDetector
from hyle.schema import init_db

class HyleMemory:
    """Four-layer memory: Hyle + Morphe + Syndesmos + Noesis."""
    def __init__(self, db_path: str = "~/.hyle/hyle.db", embedding_model: str = "all-MiniLM-L6-v2", enable_embedding: bool = True):
        init_db(db_path)
        self.raw = RawStore(db_path)
        self.index = SparseIndex(db_path)
        self.links = LinkGraph(db_path)
        self.chain = ChainRecall(self.links, self.index, self.raw)
        self._embedding_enabled = enable_embedding
        self._semantic = None
        if enable_embedding:
            try: self._semantic = VectorSearch(db_path, embedding_model)
            except ImportError: self._embedding_enabled = False
        self.novelty = KnowledgeBoundaryDetector()

    def store(self, content: str, person: str = None, topic: str = None, location: str = None, tags: list = None, emotion_score: float = 0.0, create_embedding: bool = True) -> int:
        raw_id = self.raw.store(content)
        node_id = self.index.create_node(raw_id=raw_id, summary=content[:100], person_name=person, location=location, topic=topic, tags=tags, emotion_score=emotion_score)
        if create_embedding and self._embedding_enabled and self._semantic:
            try: self._semantic.add_embedding(node_id, content)
            except Exception: pass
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
            except Exception: pass
        if not results:
            raw_results = self.raw.search_text(query, top_k)
            for r in raw_results:
                results.append({"raw": r["content"], "score": 0.5, "source": "keyword", "raw_id": r["id"]})
        return results[:top_k]

    def recall_chain(self, node_id: int, max_hops: int = 3, decay: float = 0.7) -> list:
        return self.chain.recall(node_id, max_hops, decay)

    def link(self, source_id: int, target_id: int, strength: float = 0.5, relation: str = None) -> int:
        return self.links.add_link(source_id, target_id, strength, relation)

    def _get_nodes_with_raw(self, node_ids: list) -> list:
        if not node_ids: return []
        conn = self.index._conn()
        nodes_raw = conn.execute(f"SELECT * FROM index_nodes WHERE id IN ({','.join(str(i) for i in node_ids)})").fetchall()
        raw_ids = [dict(n)["raw_id"] for n in nodes_raw]
        raws = {r["id"]: r for r in self.raw.get_batch(raw_ids)}
        results = []
        for n in nodes_raw:
            n = dict(n)
            raw = raws.get(n["raw_id"])
            results.append({"node_id": n["id"], "summary": n.get("summary", ""), "raw": raw["content"] if raw else "", "person": n.get("person_name"), "topic": n.get("topic"), "time": n.get("time_unix")})
        return results

    def stats(self) -> dict:
        return {"raw_memories": self.raw.count(), "embedding_enabled": self._embedding_enabled}
