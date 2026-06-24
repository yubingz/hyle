"""Chain recall: follow links to discover connected memories."""
from hyle.recall.link_graph import LinkGraph
from hyle.index.sparse_index import SparseIndex
from hyle.storage.raw_store import RawStore

class ChainRecall:
    def __init__(self, link_graph: LinkGraph, sparse_index: SparseIndex, raw_store: RawStore):
        self.links = link_graph
        self.index = sparse_index
        self.store = raw_store

    def recall(self, start_node_id: int, max_hops: int = 3, decay: float = 0.7, min_strength: float = 0.1) -> list:
        scored_nodes = self.links.bfs_traverse(start_node_id, max_hops, decay, min_strength)
        results = []
        all_node_ids = [nid for nid, _ in scored_nodes]
        if not all_node_ids: return results
        conn = self.index._conn()
        rows = conn.execute(f"SELECT * FROM index_nodes WHERE id IN ({','.join(str(i) for i in all_node_ids)})").fetchall()
        nodes = {r["id"]: dict(r) for r in rows}
        raw_ids = [n["raw_id"] for n in nodes.values()]
        raws = {r["id"]: r for r in self.store.get_batch(raw_ids)}
        for node_id, score in scored_nodes:
            node = nodes.get(node_id)
            if not node: continue
            raw = raws.get(node["raw_id"])
            results.append({"node_id": node_id, "score": score, "summary": node.get("summary", ""),
                "raw": raw["content"] if raw else "", "person": node.get("person_name"),
                "topic": node.get("topic"), "time": node.get("time_unix")})
        return results
