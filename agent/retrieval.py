"""Search over local text files with BM25 ranking. This is keyword retrieval, not a vector database."""
import math
from collections import Counter
from pathlib import Path

from .memory import words


def passages(folder):
    root = Path(folder).resolve()
    for path in sorted(root.glob("*")):
        if path.suffix not in (".md", ".txt") or not path.resolve().is_relative_to(root) or path.stat().st_size > 200_000:
            continue
        for block in path.read_text(encoding="utf-8").split("\n\n"):
            if block.strip():
                yield path.name, block.strip()[:600]


def search(folder, query, limit=2):
    items = [(name, text, Counter(words(text))) for name, text in passages(folder)]
    if not items:
        return []
    average = sum(sum(c.values()) for *_, c in items) / len(items)
    frequency = Counter(w for *_, c in items for w in c)
    results = []
    for name, text, counts in items:
        length, score = sum(counts.values()), 0.0
        for w in set(words(query)):
            if counts[w]:
                idf = math.log(1 + (len(items) - frequency[w] + 0.5) / (frequency[w] + 0.5))
                score += idf * counts[w] * 2.2 / (counts[w] + 1.2 * (0.25 + 0.75 * length / average))
        if score:
            results.append((score, name, text))
    return [{"file": n, "text": t} for _, n, t in sorted(results, key=lambda r: -r[0])[:limit]]
