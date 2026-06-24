"""Basic tests for Hyle memory system."""
import tempfile, os
from hyle.core import HyleMemory

def test_store_and_recall():
    with tempfile.TemporaryDirectory() as td:
        db = os.path.join(td, "test.db")
        mem = HyleMemory(db_path=db, enable_embedding=False)
        mid = mem.store("Discussed PostgreSQL migration with Alice", person="Alice", topic="database")
        assert mid > 0
        results = mem.recall("PostgreSQL")
        assert len(results) > 0
        assert "PostgreSQL" in results[0]["raw"]
        assert mem.stats()["raw_memories"] == 1

def test_link_and_chain_recall():
    with tempfile.TemporaryDirectory() as td:
        db = os.path.join(td, "test.db")
        mem = HyleMemory(db_path=db, enable_embedding=False)
        n1 = mem.store("Met Alice at the conference", person="Alice", topic="conference")
        n2 = mem.store("Alice recommended using Redis for caching", person="Alice", topic="redis")
        mem.link(n1, n2, relation="led_to_discussion")
        results = mem.recall_chain(n1, max_hops=2)
        assert len(results) > 0

def test_novelty_detection():
    from hyle.novelty import KnowledgeBoundaryDetector
    det = KnowledgeBoundaryDetector()
    assert det.is_common_knowledge("PostgreSQL is a relational database")
    assert not det.is_common_knowledge("Alice suggested using pg_dump with --jobs=4")

if __name__ == "__main__":
    test_store_and_recall()
    test_link_and_chain_recall()
    test_novelty_detection()
    print("All tests passed!")
