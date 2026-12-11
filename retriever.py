
import faiss
import json
import numpy as np

from embeddings import generate_embeddings


def load_vector_store():

    index = faiss.read_index("vector_db/index.faiss")

    with open(
        "vector_db/chunks.json",
        "r",
        encoding="utf-8"
    ) as file:
        chunks = json.load(file)

    if index.ntotal != len(chunks):
        raise ValueError("Index and metadata do not match")

    return index, chunks


def retrieve_documents(
    query,
    index,
    chunks,
    top_k=3,
    min_score=0.30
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

    top_k = min(top_k, index.ntotal)

    scores, indices = index.search(
        query_embedding,
        top_k
    )

    print("DEBUG - Scores:", scores)
    print("DEBUG - Indices:", indices)
    print("DEBUG - Minimum score:", min_score)

    results = []

    for score, idx in zip(scores[0], indices[0]):

        if idx == -1 or score < min_score:
            print("DEBUG - Rejected:", idx)
            continue

        chunk = chunks[int(idx)]

        result = {
            "chunk_id": chunk["chunk_id"],
            "source": chunk["source"],
            "page": chunk["page"],
            "text": chunk["text"],
            "score": float(score)
        }

        results.append(result)

        print("DEBUG - Accepted:", chunk["chunk_id"])

    print("DEBUG - Total results:", len(results))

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
