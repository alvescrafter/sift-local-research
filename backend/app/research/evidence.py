import re
from collections import Counter

from rank_bm25 import BM25Okapi

from app.schemas import Passage

TOKEN_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9'_-]*")


def tokenize(text: str) -> list[str]:
    return [token.lower() for token in TOKEN_RE.findall(text)]


def split_passages(text: str, max_chars: int = 1800, overlap_chars: int = 160) -> list[str]:
    paragraphs = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", text)]
    paragraphs = [p for p in paragraphs if len(p) >= 40]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        pieces = [
            paragraph[index : index + max_chars] for index in range(0, len(paragraph), max_chars)
        ]
        for piece in pieces:
            if current and len(current) + len(piece) + 2 > max_chars:
                chunks.append(current)
                overlap = current[-overlap_chars:] if overlap_chars else ""
                current = f"{overlap}\n{piece}" if overlap else piece
            else:
                current = f"{current}\n\n{piece}" if current else piece
    if current:
        chunks.append(current)
    return chunks[:80]


def select_passages(
    documents: list[tuple[str, str]],
    question: str,
    queries: list[str],
    token_budget: int = 7000,
    max_per_source: int = 4,
) -> list[Passage]:
    candidates: list[Passage] = []
    for source_id, text in documents:
        for position, chunk in enumerate(split_passages(text)):
            candidates.append(
                Passage(
                    id=f"{source_id}-p{position + 1}",
                    source_id=source_id,
                    text=chunk,
                    position=position,
                )
            )
    if not candidates:
        return []
    corpus = [tokenize(passage.text) for passage in candidates]
    bm25 = BM25Okapi(corpus)
    query = " ".join([question, *queries])
    scores = bm25.get_scores(tokenize(query))
    for passage, score in zip(candidates, scores, strict=True):
        passage.score = float(score)
    selected: list[Passage] = []
    counts: Counter[str] = Counter()
    used_tokens = 0
    for passage in sorted(candidates, key=lambda item: item.score, reverse=True):
        tokens = max(1, len(passage.text) // 4)
        if counts[passage.source_id] >= max_per_source or used_tokens + tokens > token_budget:
            continue
        if passage.score <= 0 and selected:
            continue
        selected.append(passage)
        counts[passage.source_id] += 1
        used_tokens += tokens
    return sorted(selected, key=lambda item: (item.source_id, item.position))
