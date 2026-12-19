
import faiss
import json
import numpy as np
import os
from uuid import UUID

from embeddings import generate_embeddings
from pathlib import Path
from vector_store import VECTOR_DIMENSIONS, VECTOR_DIR
from hybrid_search import fuse_rankings, rank_bm25, rerank_exact


def load_vector_store(storage_path=VECTOR_DIR):
    path = Path(storage_path)
    pointer = path / "current"
    if pointer.is_file():
        generation = UUID(pointer.read_text(encoding="ascii").strip()).hex
        path = path / "snapshots" / generation
    index_path = path / "index.faiss"
    chunks_path = path / "chunks.json"
    if not pointer.exists() and not index_path.exists() and not chunks_path.exists():
        return faiss.IndexFlatIP(VECTOR_DIMENSIONS), []
    if not index_path.is_file() or not chunks_path.is_file():
        raise ValueError("Vector store is missing its index or metadata.")
    index = faiss.read_index(str(index_path))
    with chunks_path.open(encoding="utf-8") as file:
        chunks = json.load(file)

    if index.d != VECTOR_DIMENSIONS or index.ntotal != len(chunks):
        raise ValueError("Vector dimensions or metadata counts do not match.")

    return index, chunks


def retrieve_documents(
    query,
    index,
    chunks,
    top_k=3,
    min_score=0.30,
    *,
    mode=None,
    rerank=None,
):

    if not query.strip():
        raise ValueError("Query cannot be empty")

    if top_k <= 0:
        raise ValueError("Top-K must be positive")

    if index.ntotal == 0:
        return []

    query_embedding = generate_embeddings([query])

    query_embedding = np.asarray(
        query_embedding,
        dtype=np.float32
    )

    mode = mode or os.getenv("RAG_RETRIEVAL_MODE", "dense")
    if mode not in {"dense", "hybrid"}:
        raise ValueError("Retrieval mode must be dense or hybrid.")
    if rerank is None:
        rerank = os.getenv("RAG_RERANK", "0") == "1"

    candidate_count = min(index.ntotal, top_k * 4 if mode == "hybrid" or rerank else top_k)
    scores, indices = index.search(query_embedding, candidate_count)
    similarities = {int(idx): float(score) for score, idx in zip(scores[0], indices[0]) if idx >= 0}
    ranking = [idx for idx, score in similarities.items() if score >= min_score]
    if mode == "hybrid":
        ranking = fuse_rankings(ranking, rank_bm25(query, chunks, candidate_count))
    if rerank:
        ranking = rerank_exact(query, chunks, ranking)

    results = []
    for idx in ranking[:top_k]:
        score = similarities.get(idx)
        if score is None:
            score = float(query_embedding[0] @ index.reconstruct(idx))
        chunk = chunks[idx]
        results.append({
            "chunk_id": chunk["chunk_id"],
            "source": chunk["source"],
            "page": chunk["page"],
            "text": chunk["text"],
            "score": score,
        })
    return results


if __name__ == "__main__":

    index, chunks = load_vector_store()

    query = input("Enter your question: ")

    results = retrieve_documents(
        query,
        index,
        chunks
    )

    if not results:
        print("\nNo relevant information found.")

    else:
        print("\nRetrieved documents:")

        for result in results:

            print("\nChunk ID:", result["chunk_id"])
            print("Source:", result["source"])
            print("Page:", result["page"])
            print(f"Score: {result['score']:.4f}")
            print("Text:", result["text"])
            print("-" * 50)
