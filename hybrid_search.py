"""Lightweight lexical ranking and reciprocal rank fusion."""

from collections import Counter
import math
import re

WORD = re.compile(r"[\w]+(?:[.-][\w]+)*")
STOP_WORDS = frozenset("a an and are as at be by for from how in is it of on or that the this to was what when where which who with".split())


def terms(text):
    return [word for word in WORD.findall(text.casefold()) if word not in STOP_WORDS]


def rank_bm25(query, chunks, limit):
    query_terms = set(terms(query))
    if not query_terms or not chunks:
        return []
    documents = [Counter(terms(f"{chunk['source']} {chunk['text']}")) for chunk in chunks]
    lengths = [sum(words.values()) for words in documents]
    average_length = sum(lengths) / len(chunks) or 1
    weights = {}
    for word in sorted(query_terms):
        count = sum(word in words for words in documents)
        weights[word] = math.log1p((len(chunks) - count + 0.5) / (count + 0.5))

    scores = {}
    for idx, words in enumerate(documents):
        length_factor = 1.2 * (0.25 + 0.75 * lengths[idx] / average_length)
        matched = weights.keys() & words.keys()
        if matched:
            scores[idx] = sum(
                weights[word] * 2.2 * words[word] / (words[word] + length_factor)
                for word in sorted(matched)
            )
    return sorted(scores, key=scores.get, reverse=True)[:limit]


def fuse_rankings(*rankings):
    scores = Counter()
    for ranking in rankings:
        for rank, idx in enumerate(ranking, start=1):
            scores[idx] += 1 / (60 + rank)
    return sorted(scores, key=scores.get, reverse=True)


def rerank_exact(query, chunks, ranking):
    """Prefer contiguous query-term matches and remove repeated text on a page."""
    phrase = " ".join(terms(query))
    if phrase:
        ranking = sorted(
            ranking, key=lambda idx: phrase in " ".join(terms(chunks[idx]["text"])),
            reverse=True,
        )

    seen = set()
    unique = []
    for idx in ranking:
        chunk = chunks[idx]
        key = (chunk["source"], chunk["page"], " ".join(chunk["text"].split()))
        if key not in seen:
            seen.add(key)
            unique.append(idx)
    return unique
