"""Hyle Consciousness Layer: Distill behavior patterns from memories.

SOUL = who I want to be (static)
CONSCIOUSNESS = who I actually am (dynamic, distilled from memories)

Analyzes: values, preferences, decision styles, behavior patterns.
"""
import re
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path


@dataclass
class BehaviorPattern:
    name: str
    frequency: float  # 0-1
    confidence: float  # 0-1
    evidence_count: int = 0
    examples: List[str] = field(default_factory=list)


@dataclass
class ValueExtraction:
    dimension: str
    score: float
    evidence_count: int = 0
    key_phrases: List[str] = field(default_factory=list)


@dataclass
class ConsciousnessProfile:
    values: List[ValueExtraction] = field(default_factory=list)
    behavior_patterns: List[BehaviorPattern] = field(default_factory=list)
    decision_style: str = "unknown"
    top_keywords: List[str] = field(default_factory=list)
    total_memories_analyzed: int = 0
    analysis_time: str = ""


# Keyword maps
_VALUE_KEYWORDS = {
    "效率": ["效率", "快速", "高效", "优化", "简化"],
    "质量": ["质量", "精确", "准确", "严谨", "细致"],
    "创新": ["创新", "新颖", "突破", "探索", "尝试"],
    "稳定": ["稳定", "可靠", "安全", "保守", "稳妥"],
    "成长": ["成长", "学习", "进步", "提升", "积累"],
}

_DECISION_KEYWORDS = {
    "分析型": ["分析", "研究", "数据", "证据", "逻辑", "评估", "比较"],
    "直觉型": ["感觉", "直觉", "大概", "估计", "经验"],
    "谨慎型": ["确认", "核实", "稳妥", "保守", "考虑周全"],
    "果断型": ["立即", "马上", "果断", "快速", "干脆"],
}

_BEHAVIOR_PATTERNS = [
    (r"每[天周日周月年季]", "周期性行为"),
    (r"通常|一般|往往|经常", "习惯性行为"),
    (r"当.*时|如果.*就", "条件性行为"),
    (r"先.*再|首先.*然后", "序列性行为"),
]


class ConsciousnessAnalyzer:
    """Distill consciousness profile from stored memories."""

    def __init__(self, db_path: str = "~/.hyle/hyle.db"):
        self.db_path = str(Path(db_path).expanduser())

    def _conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def analyze(self, limit: int = 500) -> ConsciousnessProfile:
        """Run full consciousness analysis on stored memories."""
        texts = self._fetch_texts(limit)
        if not texts:
            return ConsciousnessProfile(analysis_time=datetime.now().isoformat())

        values = self._analyze_values(texts)
        patterns = self._analyze_behaviors(texts)
        decision = self._analyze_decision_style(texts)
        keywords = self._extract_keywords(texts)

        return ConsciousnessProfile(
            values=values,
            behavior_patterns=patterns,
            decision_style=decision,
            top_keywords=keywords,
            total_memories_analyzed=len(texts),
            analysis_time=datetime.now().isoformat(),
        )

    def _fetch_texts(self, limit: int) -> List[str]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT content FROM raw_memories ORDER BY timestamp DESC LIMIT ?", (limit,)
            ).fetchall()
        return [r["content"] for r in rows if r["content"]]

    def _analyze_values(self, texts: List[str]) -> List[ValueExtraction]:
        found = defaultdict(lambda: {"count": 0, "phrases": []})
        for text in texts:
            t = text.lower()
            for dim, keywords in _VALUE_KEYWORDS.items():
                for kw in keywords:
                    if kw in t:
                        found[dim]["count"] += 1
                        if kw not in found[dim]["phrases"]:
                            found[dim]["phrases"].append(kw)

        results = []
        for dim, data in found.items():
            results.append(ValueExtraction(
                dimension=dim,
                score=min(data["count"] / 10, 1.0),
                evidence_count=data["count"],
                key_phrases=data["phrases"][:5],
            ))
        results.sort(key=lambda x: x.score, reverse=True)
        return results[:8]

    def _analyze_behaviors(self, texts: List[str]) -> List[BehaviorPattern]:
        found = defaultdict(lambda: {"count": 0, "examples": []})
        for text in texts:
            for pattern, name in _BEHAVIOR_PATTERNS:
                if re.search(pattern, text):
                    found[name]["count"] += 1
                    if len(found[name]["examples"]) < 3:
                        found[name]["examples"].append(text[:80])

        total = len(texts) or 1
        results = []
        for name, data in found.items():
            results.append(BehaviorPattern(
                name=name,
                frequency=data["count"] / total,
                confidence=min(data["count"] / 3, 1.0),
                evidence_count=data["count"],
                examples=data["examples"],
            ))
        results.sort(key=lambda x: x.frequency, reverse=True)
        return results

    def _analyze_decision_style(self, texts: List[str]) -> str:
        scores = defaultdict(int)
        for text in texts:
            t = text.lower()
            for style, keywords in _DECISION_KEYWORDS.items():
                for kw in keywords:
                    if kw in t:
                        scores[style] += 1
        if not scores:
            return "unknown"
        return max(scores, key=scores.get)

    def _extract_keywords(self, texts: List[str]) -> List[str]:
        # Simple word extraction
        all_text = " ".join(texts)
        # Chinese chars
        cn = re.findall(r"[\u4e00-\u9fff]{2,}", all_text)
        # English words
        en = re.findall(r"[a-zA-Z]{3,}", all_text.lower())
        counter = Counter(cn + en)
        # Filter common stop words
        stops = {"the", "and", "for", "that", "this", "with", "from", "are", "was", "were", "been", "have", "has", "had"}
        for s in stops:
            counter.pop(s, None)
        return [w for w, _ in counter.most_common(20)]

    def generate_report(self, profile: ConsciousnessProfile) -> str:
        """Generate readable CONSCIOUSNESS report."""
        lines = ["# Consciousness Profile", ""]
        lines.append(f"Analyzed {profile.total_memories_analyzed} memories at {profile.analysis_time}")
        lines.append("")

        if profile.values:
            lines.append("## Values")
            for v in profile.values[:5]:
                bar = "█" * int(v.score * 10) + "░" * (10 - int(v.score * 10))
                lines.append(f"- **{v.dimension}**: {bar} ({v.score:.2f}, {v.evidence_count} hits)")
            lines.append("")

        if profile.behavior_patterns:
            lines.append("## Behavior Patterns")
            for p in profile.behavior_patterns[:5]:
                lines.append(f"- **{p.name}**: frequency={p.frequency:.2f}, confidence={p.confidence:.2f}")
            lines.append("")

        lines.append(f"## Decision Style: {profile.decision_style}")
        lines.append("")
        lines.append(f"## Top Keywords: {', '.join(profile.top_keywords[:10])}")
        return "\n".join(lines)
