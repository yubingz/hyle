# Hyle

> **ὕλη** (Ancient Greek: *hyle*) — Aristotle's concept of *matter*, the raw substrate that takes form.

**Lossless Memory with Sparse Recall** — a four-layer memory architecture for AI agents.

## Architecture

```
┌─────────────────────────────────────────────────┐
│                   Noesis Layer                   │  ← Semantic search (embeddings)
│              vector_search.py                    │
├─────────────────────────────────────────────────┤
│                 Syndesmos Layer                  │  ← Link graph + chain recall
│           link_graph.py + chain_recall.py        │
├─────────────────────────────────────────────────┤
│                  Morphe Layer                    │  ← Sparse index (person, topic, tags)
│               sparse_index.py                    │
├─────────────────────────────────────────────────┤
│                   Hyle Layer                     │  ← Zero-loss raw text storage
│                 raw_store.py                     │
└─────────────────────────────────────────────────┘
```

### v0.2.0: Advanced Cognitive Layers

| Module | Purpose |
|--------|---------|
| `affective.py` | Emotion weight — valence/arousal modulates memory decay |
| `forgetting.py` | Adaptive forgetting — rate-distortion + SM-2 spaced repetition |
| `persona.py` | OCEAN personality — distill Big Five from memory content |
| `consciousness.py` | Consciousness — values, preferences, decision styles |
| `narrative.py` | Narrative intelligence — 5-step pipeline for coherent stories |
| `novelty.py` | Knowledge boundary — detect LLM common knowledge vs. user-specific info |

## Quick Start

```python
from hyle import HyleMemory

mem = HyleMemory()  # defaults to ~/.hyle/hyle.db

# Store
n1 = mem.store("Discussed project timeline with Alice", person="Alice", topic="project")
n2 = mem.store("Alice suggested using Rust for the API", person="Alice", topic="project")

# Link
mem.link(n1, n2, strength=0.8, relation="then")

# Recall
results = mem.recall("Alice project")

# Chain recall (follow links)
chain = mem.recall_chain(n1, max_hops=3)

# v0.2.0: Emotion analysis
emotion = mem.get_emotion("I'm so excited about this breakthrough!")

# v0.2.0: Lifecycle management
state = mem.evaluate_lifecycle(n1)  # ACTIVE/SLEEP/ARCHIVE/DELETE

# v0.2.0: Spaced repetition
mem.review(n1, quality=4)  # SM-2, quality 0-5

# v0.2.0: Persona
persona = mem.update_persona()

# v0.2.0: Narrative
story = mem.narrate("project with Alice", seed_node_ids=[n1, n2])
print(story["narrative_text"])
```

## The Knowledge Pollution Problem

Standard AI memory systems store everything, including LLM common knowledge ("Python is a programming language"). This pollutes the knowledge base with noise an LLM already knows.

**Hyle's solution:** `KnowledgeBoundaryDetector` distinguishes LLM common knowledge from user-specific information, only storing what's genuinely novel.

## Design Philosophy

| Principle | Implementation |
|-----------|---------------|
| **Zero loss** | Raw text stored verbatim — never summarized away |
| **Sparse index** | Morphe layer adds lightweight metadata, not heavy vectors |
| **Chain recall** | Follow links to discover connected memories (BFS with decay) |
| **Optional embedding** | Works without sentence-transformers; keyword fallback |
| **Single SQLite** | No external services needed |

## Installation

```bash
pip install hyle                    # Core only (keyword search)
pip install hyle[semantic]          # + embedding search (sentence-transformers)
```

## Name

**Hyle** (ὕλη) = *matter* / *substrate* in Aristotle's metaphysics. The raw material that takes *form* (morphe).

- **Hyle** = raw memories (the matter)
- **Morphe** = sparse index (the form imposed on matter)
- **Syndesmos** = links (the binding between formed memories)
- **Noesis** = semantic understanding (the comprehension of it all)

## License

MIT
