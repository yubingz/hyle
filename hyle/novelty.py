"""Knowledge Boundary Detector."""
import re

class KnowledgeBoundaryDetector:
    COMMON_PATTERNS = [
        r"\b(is a|are|was a|were)\s+(\w+\s+)?(database|framework|language|software|tool|platform|system)\b",
        r"\b(is located in|is the capital of|is known for)\b",
    ]

    def __init__(self, llm_helper=None):
        self.llm_helper = llm_helper
        self._compiled = [re.compile(p, re.IGNORECASE) for p in self.COMMON_PATTERNS]

    def is_common_knowledge(self, text: str) -> bool:
        for pattern in self._compiled:
            if pattern.search(text):
                return True
        return False

    def novelty_score(self, text: str) -> float:
        if self.is_common_knowledge(text):
            return 0.1
        return 0.6

    def should_store(self, text: str, threshold: float = 0.3) -> bool:
        return self.novelty_score(text) >= threshold
