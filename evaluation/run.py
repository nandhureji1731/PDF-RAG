"""Run with python -m evaluation.run against a synthetic PDF corpus."""

import argparse
import json
from math import log2
import re
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from time import perf_counter

import pymupdf

from multi_ingestion import build_candidate
from retriever import load_vector_store, retrieve_documents

DOCUMENTS = {
    "orchid.pdf": [
        "Orchid controller setup. Hold the service button for five seconds to enter calibration.",
        "The Orchid battery fits a compartment measuring 218 mm by 136 mm.",
    ],
    "cedar.pdf": [
        "The Cedar relay fault code is XZ-718. Reset the relay after inspecting the fuse.",
        "The Cedar relay is rated for 24 volts DC.",
    ],
    "willow.pdf": [
        "Replace the Willow air filter every 90 days. Install with the airflow arrow pointing up.",
        "The Willow enclosure uses two stainless steel fasteners.",
    ],
    "maple.pdf": [
        "The Maple relay requires 48 volts DC. Its spare connector is MX-52.",
        "Clean the Maple inlet every 30 days with a dry cloth.",
    ],
}

QUESTIONS = [
    ("How do I start calibrating Orchid?", ("orchid.pdf", 1)),
    ("Which unit has a 218 mm by 136 mm battery compartment?", ("orchid.pdf", 2)),
    ("XZ-718", ("cedar.pdf", 1)),
    ("What voltage does the Cedar relay require?", ("cedar.pdf", 2)),
    ("How frequently should I change the Willow air filter?", ("willow.pdf", 1)),
    ("How many fasteners secure the Willow enclosure?", ("willow.pdf", 2)),
    ("MX-52 spare connector", ("maple.pdf", 1)),
    ("When does the Maple inlet need cleaning?", ("maple.pdf", 2)),
]
COMPARISONS = [
    ("Compare the voltage ratings of the Cedar and Maple relays.",
     {("cedar.pdf", 2), ("maple.pdf", 1)}),
    ("Compare cleaning or replacement intervals for the Maple inlet and Willow air filter.",
     {("maple.pdf", 2), ("willow.pdf", 1)}),
]


def evaluate(index, chunks, mode, rerank=False, k=3):
    reciprocal_ranks, times, precision, recall, ndcg = [], [], [], [], []
    cases = [(query, {source}) for query, source in QUESTIONS] + COMPARISONS
    for query, sources in cases:
        started = perf_counter()
        results = retrieve_documents(query, index, chunks, top_k=k, mode=mode, rerank=rerank)
        times.append((perf_counter() - started) * 1000)
        hits = []
        matched = set()
        for rank, item in enumerate(results, 1):
            source = item["source"], item["page"]
            if source in sources and source not in matched:
                matched.add(source)
                hits.append(rank)
        reciprocal_ranks.append(1 / hits[0] if hits else 0)
        precision.append(len(hits) / k)
        recall.append(len(hits) / len(sources))
        ideal = sum(1 / log2(rank + 1) for rank in range(1, min(k, len(sources)) + 1))
        ndcg.append(sum(1 / log2(rank + 1) for rank in hits) / ideal)
    hit_rate = mean(rank > 0 for rank in reciprocal_ranks)
    return {
        "questions": len(cases),
        "precision_at_k": mean(precision),
        "recall_at_k": mean(recall),
        "hit_rate_at_k": hit_rate,
        "ndcg_at_k": mean(ndcg),
        "mean_reciprocal_rank": mean(reciprocal_ranks),
        "mean_retrieval_ms": round(mean(times), 2),
    }


def evaluate_generation(index, chunks):
    """Check expected text and citation pairs with the configured live provider."""
    # Validate every excerpt before allowing a live run, even if this function
    # is called by a runner other than the synthetic fixture builder below.
    expected_pages = {
        (source, page): text
        for source, pages in DOCUMENTS.items()
        for page, text in enumerate(pages, start=1)
    }
    for chunk in chunks:
        expected = expected_pages.get((chunk["source"], chunk["page"]))
        if chunk["text"] != expected:
            raise ValueError("Live evaluation only accepts the built-in synthetic fixture.")

    from rag_pipeline import stream_question

    standalone = [
        ("How many seconds should I hold the Orchid service button?", ("five seconds", "5 seconds"), "orchid.pdf", 1),
        ("What fault code does the Cedar relay use?", ("xz-718",), "cedar.pdf", 1),
        ("When should I replace the Willow air filter?", ("90 days",), "willow.pdf", 1),
    ]
    cases = [(question, expected, {(source, page)}, [])
             for question, expected, source, page in standalone]
    cases.extend([
        ("What voltage does it need?", ("48 volts", "48 v"), {("maple.pdf", 1)}, [
            {"role": "user", "text": "What is the Maple relay spare connector?"},
            {"role": "assistant", "text": "The Maple relay spare connector is MX-52."},
        ]),
        ("What is the warranty duration for the Maple relay?",
         ("not available", "not specify", "no information", "not mentioned", "does not provide",
          "does not state", "no relevant information", "not provided", "not specified"),
         set(), []),
    ])
    results = []
    for question, expected, citations, history in cases:
        started = perf_counter()
        first_text_ms = None
        answer = []
        retrieved = set()
        for event, payload in stream_question(question, index, chunks, history):
            if event == "delta":
                if first_text_ms is None:
                    first_text_ms = round((perf_counter() - started) * 1000)
                answer.append(payload["text"])
            elif event == "sources":
                retrieved = {(item["source"], item["page"]) for item in payload}
        answer = "".join(answer).casefold()
        cited = {(source, int(page)) for source, page in re.findall(r"\[([^\[\]\n]+\.pdf), p\. (\d+)\]", answer)}
        results.append({
            "question": question,
            "expected_text_present": any(text in answer for text in expected),
            "case": "follow_up" if history else "answerable" if citations else "insufficient_evidence",
            "expected_citations_present": citations <= cited if citations else None,
            "all_detected_citations_retrieved": cited <= retrieved if cited else None,
            "first_text_ms": first_text_ms,
            "total_ms": round((perf_counter() - started) * 1000),
        })
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-generation", action="store_true", help="send synthetic questions to Gemini")
    options = parser.parse_args()
    with TemporaryDirectory() as directory:
        workspace = Path(directory)
        for filename, pages in DOCUMENTS.items():
            with pymupdf.open() as document:
                for text in pages:
                    document.new_page().insert_text((72, 72), text)
                document.save(workspace / filename)
        started = perf_counter()
        count, documents = build_candidate(workspace, workspace / "index", workspace / "empty")
        indexing_ms = round((perf_counter() - started) * 1000, 2)
        index, chunks = load_vector_store(workspace / "index")
        report = {
            "k": 3,
            "documents": documents,
            "vectors": count,
            "cold_index_build_ms": indexing_ms,
            "dense": evaluate(index, chunks, "dense"),
            "hybrid": evaluate(index, chunks, "hybrid"),
            "hybrid_reranked": evaluate(index, chunks, "hybrid", rerank=True),
        }
        if options.live_generation:
            report["live_generation"] = evaluate_generation(index, chunks)
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
