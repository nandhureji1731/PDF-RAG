import faiss
import numpy as np
import json

from pathlib import Path
from ingestion import ingest_document


def create_index(embeddings):

    embeddings = np.asarray(
        embeddings,
        dtype=np.float32
    )

    dimension = embeddings.shape[1]

    index = faiss.IndexFlatIP(dimension)

    index.add(embeddings)

    return index


def add_documents(index, existing_chunks,
                  new_chunks, new_embeddings):

    new_embeddings = np.asarray(
        new_embeddings,
        dtype=np.float32
    )

    if new_embeddings.ndim != 2:
        raise ValueError("Invalid embedding shape")

    if new_embeddings.shape[1] != index.d:
        raise ValueError("Embedding dimensions do not match")

    if len(new_chunks) != len(new_embeddings):
        raise ValueError("Chunk and embedding counts do not match")

    if index.ntotal != len(existing_chunks):
        raise ValueError("Existing index and metadata do not match")

    updated_index = faiss.clone_index(index)

    updated_chunks = existing_chunks.copy()

    for chunk in new_chunks:

        chunk = chunk.copy()

        chunk["chunk_id"] = len(updated_chunks) + 1

        updated_chunks.append(chunk)

    updated_index.add(new_embeddings)

    return updated_index, updated_chunks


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

        json.dump(
            chunks,
            file,
            indent=4,
            ensure_ascii=False
        )


if __name__ == "__main__":

    chunks, embeddings = ingest_document(
        "documents/sample.pdf"
    )

    index = create_index(embeddings)

def remove_document(index, existing_chunks, filename):

    # Validate existing vector store
    if index.ntotal != len(existing_chunks):
        raise ValueError(
            "Index and metadata counts do not match"
        )

    # Find vector positions belonging to the document
    positions_to_remove = []

    for position, chunk in enumerate(existing_chunks):

        if chunk["source"] == filename:

            positions_to_remove.append(position)

    # Check whether the document exists
    if not positions_to_remove:

        raise ValueError("Document not found")

    # Convert positions into a NumPy array
    vector_ids = np.asarray(
        positions_to_remove,
        dtype=np.int64
    )

    # Clone existing FAISS index
    updated_index = faiss.clone_index(index)

    # Remove selected vectors
    removed_vectors = updated_index.remove_ids(
        vector_ids
    )

    # Create updated metadata
    updated_chunks = []

    for chunk in existing_chunks:

        if chunk["source"] != filename:

            chunk = chunk.copy()

            chunk["chunk_id"] = len(updated_chunks) + 1

            updated_chunks.append(chunk)

    # Verify successful removal
    if removed_vectors != len(positions_to_remove):

        raise ValueError("Vector removal count mismatch")

    if updated_index.ntotal != len(updated_chunks):

        raise ValueError(
            "Updated index and metadata counts do not match"
        )

    return updated_index, updated_chunks, int(removed_vectors)

    save_index(index, chunks)

    print("FAISS index created successfully")
    print("Vector dimensions:", index.d)
    print("Total stored vectors:", index.ntotal)
    print("Index trained:", index.is_trained)