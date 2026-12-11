
import faiss
import numpy as np
import json
from pathlib import Path

from ingestion import ingest_document


def create_index(embeddings):

    embeddings = np.asarray(embeddings, dtype=np.float32)

    dimension = embeddings.shape[1]

    index = faiss.IndexFlatIP(dimension)

    index.add(embeddings)

    return index


def save_index(index, chunks):

    storage_path = Path("vector_db")
    storage_path.mkdir(exist_ok=True)

    faiss.write_index(
        index,
        str(storage_path / "index.faiss")
    )

    with open(
        storage_path / "chunks.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(chunks, file, indent=4, ensure_ascii=False)


if __name__ == "__main__":

    chunks, embeddings = ingest_document(
        "documents/sample.pdf"
    )

    index = create_index(embeddings)

    save_index(index, chunks)

    print("FAISS index created successfully")
    print("Vector dimensions:", index.d)
    print("Total stored vectors:", index.ntotal)
    print("Index trained:", index.is_trained)
    print("Vector index and metadata saved successfully")
