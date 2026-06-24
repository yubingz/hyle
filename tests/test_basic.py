"""Tests for Hyle v0.2.0 - basic + advanced features."""
import os
import tempfile
from hyle.core import HyleMemory


def _make_mem():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    mem = HyleMemory(path, enable_embedding=False)
    mem.db_path = path
    return mem


def test_store_and_recall():
    mem = _make_mem()
    n1 = mem.store("Python is great for AI", topic="programming")
    n2 = mem.store("Machine learning models need data", topic="AI")
    results = mem.recall("AI")
    assert len(results) >= 1
    assert any("AI" in (r.get("raw", "") or r.get("summary", "")) for r in results)
    os.unlink(mem.db_path)


def test_link_and_chain_recall():
    mem = _make_mem()
    n1 = mem.store("Event A happened", topic="events")
    n2 = mem.store("Event B followed", topic="events")
    n3 = mem.store("Unrelated event", topic="other")
    mem.link(n1, n2, strength=0.8, relation="then")
    chain = mem.recall_chain(n1, max_hops=2)
    assert any(c["node_id"] == n2 for c in chain)
    os.unlink(mem.db_path)


def test_novelty_detection():
    from hyle.novelty import KnowledgeBoundaryDetector
    det = KnowledgeBoundaryDetector()
    assert det.is_common_knowledge("Python is a programming language")
    assert not det.is_common_knowledge("My cat likes to sit on the keyboard")
    assert det.novelty_score("Python is a programming language") < 0.3
    assert det.novelty_score("My unique experience today") > 0.3


def test_affective():
    from hyle.affective import analyze_emotion
    result = analyze_emotion("今天真开心！太棒了！")
    assert result.valence > 0.5  # positive
    assert result.arousal > 0.5  # excited

    neutral = analyze_emotion("这是一条普通消息")
    assert 0.3 <= neutral.valence <= 0.7  # roughly neutral


def test_forgetting():
    mem = _make_mem()
    n1 = mem.store("Recent memory", topic="test")
    result = mem.evaluate_lifecycle(n1)
    assert result["state"] in ["active", "sleep", "archive", "delete"]
    assert result["distortion"] < 1.0

    # SM-2 review
    review = mem.review(n1, quality=4)
    assert "interval_days" in review
    assert review["ease_factor"] >= 1.3
    os.unlink(mem.db_path)


def test_persona():
    mem = _make_mem()
    mem.store("探索新技术和创新方案", topic="innovation")
    mem.store("严谨地分析和评估数据", topic="analysis")
    mem.store("与团队合作分享经验", topic="collaboration")

    # Update persona from stored texts
    persona = mem.update_persona(limit=100)
    assert "openness" in persona
    assert "conscientiousness" in persona
    assert 0.1 <= persona["openness"] <= 0.9
    os.unlink(mem.db_path)


def test_consciousness():
    mem = _make_mem()
    mem.store("每天早上先检查邮件再开始工作", topic="routine")
    mem.store("分析数据后做出决策", topic="decision")
    mem.store("创新方法解决复杂问题", topic="innovation")

    result = mem.analyze_consciousness(limit=100)
    assert "values" in result
    assert "decision_style" in result
    assert "top_keywords" in result
    os.unlink(mem.db_path)


def test_narrative():
    mem = _make_mem()
    n1 = mem.store("项目启动会议，讨论了技术方案", topic="project")
    n2 = mem.store("完成了原型开发，效果不错", topic="project")
    mem.link(n1, n2, strength=0.7, relation="then")

    result = mem.narrate("项目进展", seed_node_ids=[n1, n2])
    assert "segments" in result
    assert len(result["segments"]) >= 1
    assert "narrative_text" in result
    os.unlink(mem.db_path)


if __name__ == "__main__":
    test_store_and_recall()
    print("✅ test_store_and_recall")
    test_link_and_chain_recall()
    print("✅ test_link_and_chain_recall")
    test_novelty_detection()
    print("✅ test_novelty_detection")
    test_affective()
    print("✅ test_affective")
    test_forgetting()
    print("✅ test_forgetting")
    test_persona()
    print("✅ test_persona")
    test_consciousness()
    print("✅ test_consciousness")
    test_narrative()
    print("✅ test_narrative")
    print("\n🎉 All 8 tests passed!")
