"""Hyle Affective Layer: Emotion weight for memory decay modulation.

Valence (0-1) x Arousal (0-1) -> decay_modifier (0.5-1.0)
High arousal memories decay slower (live longer).
"""
import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class EmotionCategory(Enum):
    JOY = "joy"
    SADNESS = "sadness"
    ANGER = "anger"
    FEAR = "fear"
    SURPRISE = "surprise"
    DISGUST = "disgust"
    TRUST = "trust"
    ANTICIPATION = "anticipation"
    NEUTRAL = "neutral"


@dataclass
class EmotionData:
    valence: float = 0.5  # 0=negative, 1=positive
    arousal: float = 0.5  # 0=calm, 1=excited
    category: EmotionCategory = EmotionCategory.NEUTRAL

    def __post_init__(self):
        self.valence = max(0.0, min(1.0, self.valence))
        self.arousal = max(0.0, min(1.0, self.arousal))

    @property
    def is_high_arousal(self) -> bool:
        return self.arousal >= 0.7

    @property
    def decay_modifier(self) -> float:
        """High arousal -> low decay (longer life). Range [0.5, 1.0]."""
        modifier = 1.0 - (self.arousal * 0.5)
        if self.valence >= 0.5:
            modifier *= 0.9  # positive bonus
        return max(0.5, min(1.0, modifier))

    @property
    def arousal_modulator(self) -> float:
        """Lifespan multiplier. Range [1.0, 2.0]."""
        return 1.0 + self.arousal


# Simplified keyword-based analyzer (no external deps)
_POSITIVE = {
    "好", "棒", "优秀", "开心", "快乐", "高兴", "满意", "喜欢", "爱", "幸福",
    "成功", "兴奋", "激动", "美好", "完美", "赞", "舒服", "温暖", "感动",
    "good", "great", "excellent", "happy", "joy", "love", "wonderful",
    "amazing", "fantastic", "awesome", "beautiful", "perfect",
}
_NEGATIVE = {
    "坏", "差", "糟糕", "难过", "悲伤", "痛苦", "失望", "讨厌", "恨", "愤怒",
    "恐惧", "害怕", "担心", "焦虑", "郁闷", "伤心", "失败", "挫折", "遗憾",
    "bad", "terrible", "awful", "sad", "angry", "hate", "fear", "worried",
    "anxious", "depressed", "disappointed", "upset", "frustrated",
}
_HIGH_AROUSAL = {
    "激动", "兴奋", "震惊", "暴怒", "狂喜", "惊恐", "极度", "超级",
    "excited", "thrilled", "shocked", "furious", "ecstatic", "terrified",
}


def analyze_emotion(text: str) -> EmotionData:
    """Analyze text emotion using keyword matching."""
    if not text or not text.strip():
        return EmotionData()

    t = text.lower()
    pos = sum(1 for w in _POSITIVE if w in t)
    neg = sum(1 for w in _NEGATIVE if w in t)
    high = sum(1 for w in _HIGH_AROUSAL if w in t)

    total = pos + neg
    valence = pos / total if total > 0 else 0.5
    arousal = 0.5 + (0.3 * min(1.0, total / 5.0)) + (0.2 * min(1.0, high / 3.0))
    arousal = min(1.0, arousal)

    # Categorize
    if arousal < 0.4:
        cat = EmotionCategory.NEUTRAL
    elif valence > 0.6:
        cat = EmotionCategory.JOY if arousal > 0.7 else EmotionCategory.TRUST
    elif valence < 0.4:
        cat = EmotionCategory.ANGER if arousal > 0.7 else EmotionCategory.SADNESS
    else:
        cat = EmotionCategory.NEUTRAL

    return EmotionData(valence=valence, arousal=arousal, category=cat)
