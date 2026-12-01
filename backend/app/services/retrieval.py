"""Chunking and lexical (BM25) retrieval over a case file.

A vector database is unnecessary at case-file scale: small files are sent whole, and larger
ones are narrowed with BM25, which is fast, dependency-free and works on Indian scripts.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    document_id: str
    document_name: str
    page: int
    order: int  # position within the case file, used to restore reading order
    text: str


_TOKEN_RE = re.compile(r"\w+", re.UNICODE)
_STOPWORDS = frozenset(
    "a an and are as at be by for from has have in is it its of on or that the this to was were which with "
    "what who whom when where why how did does do can could would should shall will may".split()
)


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if t not in _STOPWORDS and len(t) > 1]


def chunk_document(
    document_id: str, name: str, pages: list[str], start_order: int = 0, target_chars: int = 1500
) -> list[Chunk]:
    chunks: list[Chunk] = []
    order = start_order
    for page_no, page in enumerate(pages, start=1):
        buffer = ""
        for para in (p.strip() for p in page.split("\n\n")):
            if not para:
                continue
            while len(para) > target_chars * 2:  # split very long paragraphs
                chunks.append(Chunk(document_id, name, page_no, order, para[:target_chars]))
                order += 1
                para = para[target_chars:]
            if buffer and len(buffer) + len(para) > target_chars:
                chunks.append(Chunk(document_id, name, page_no, order, buffer))
                order += 1
                buffer = ""
            buffer = f"{buffer}\n\n{para}" if buffer else para
        if buffer:
            chunks.append(Chunk(document_id, name, page_no, order, buffer))
            order += 1
    return chunks


class BM25:
    def __init__(self, documents: list[list[str]], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1, self.b = k1, b
        self.doc_freqs = [Counter(doc) for doc in documents]
        self.doc_lens = [len(doc) for doc in documents]
        self.avg_len = (sum(self.doc_lens) / len(documents)) if documents else 0.0
        df: Counter[str] = Counter()
        for doc in documents:
            df.update(set(doc))
        n = len(documents)
        self.idf = {term: math.log(1 + (n - freq + 0.5) / (freq + 0.5)) for term, freq in df.items()}

    def scores(self, query: list[str]) -> list[float]:
        out = []
        for freqs, length in zip(self.doc_freqs, self.doc_lens, strict=True):
            score = 0.0
            for term in query:
                tf = freqs.get(term)
                if not tf:
                    continue
                denom = tf + self.k1 * (1 - self.b + self.b * length / (self.avg_len or 1))
                score += self.idf.get(term, 0.0) * tf * (self.k1 + 1) / denom
            out.append(score)
        return out


def select_chunks(chunks: list[Chunk], query: str, max_chars: int) -> list[Chunk]:
    """Everything if it fits; otherwise the best BM25 matches, returned in reading order."""
    if sum(len(c.text) for c in chunks) <= max_chars:
        return chunks
    bm25 = BM25([tokenize(c.text) for c in chunks])
    ranked = sorted(zip(bm25.scores(tokenize(query)), chunks, strict=True), key=lambda pair: pair[0], reverse=True)
    selected: list[Chunk] = []
    used = 0
    for _, chunk in ranked:
        if used + len(chunk.text) > max_chars:
            continue
        selected.append(chunk)
        used += len(chunk.text)
    return sorted(selected, key=lambda c: c.order)
