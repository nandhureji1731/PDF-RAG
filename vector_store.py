import faiss
import numpy as np
import json
import os

from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

VECTOR_DIMENSIONS = 384
VECTOR_DIR = Path(os.getenv("RAG_VECTOR_DIR", "vector_db"))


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


def save_index(index, chunks, storage_path=VECTOR_DIR):
    storage_path = Path(storage_path)
    storage_path.mkdir(parents=True, exist_ok=True)
    if index.d != VECTOR_DIMENSIONS or index.ntotal != len(chunks):
        raise ValueError("Vector dimensions or metadata counts do not match.")
    manifests = storage_path / "snapshots"
    manifests.mkdir(exist_ok=True)
    generation = uuid4().hex
    with TemporaryDirectory(dir=storage_path) as temporary:
        staging = Path(temporary) / "snapshot"
        staging.mkdir()
        faiss.write_index(index, str(staging / "index.faiss"))
        with (staging / "chunks.json").open("w", encoding="utf-8") as file:
            json.dump(chunks, file, ensure_ascii=False)
        staging.rename(manifests / generation)
        pointer = Path(temporary) / "current"
        pointer.write_text(generation, encoding="ascii")
        # A reader sees either the old pair or the complete new pair.
        pointer.replace(storage_path / "current")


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
