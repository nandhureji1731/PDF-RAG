import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np

from ingestion import ingest_document
from retriever import load_vector_store
from vector_store import VECTOR_DIR, create_index, save_index


def ingest_all_documents(folder_path="documents"):

    folder = Path(folder_path)

    pdf_files = sorted(path for path in folder.iterdir() if path.is_file() and path.suffix.lower() == ".pdf")

    if not pdf_files:
        raise ValueError("No PDF documents found")

    all_chunks = []
    all_embeddings = []

    for pdf_path in pdf_files:

        print(f"\nProcessing: {pdf_path.name}")

        chunks, embeddings = ingest_document(pdf_path)

        if not chunks:
            continue

        for chunk in chunks:

            chunk["chunk_id"] = len(all_chunks) + 1

            all_chunks.append(chunk)

        all_embeddings.append(embeddings)

        print(f"Chunks generated: {len(chunks)}")

    if not all_embeddings:
        raise ValueError("No document embeddings generated")

    combined_embeddings = np.vstack(all_embeddings)

    return all_chunks, combined_embeddings


def build_candidate(folder, output, reference=VECTOR_DIR):
    output = Path(output).resolve()
    if output.exists() or output == Path(reference).resolve():
        raise ValueError("Choose a new candidate directory.")
    _, previous_chunks = load_vector_store(reference)
    chunks, embeddings = ingest_all_documents(folder)
    index = create_index(embeddings)
    sources = {chunk["source"] for chunk in chunks}
    if {chunk["source"] for chunk in previous_chunks} - sources:
        raise ValueError("Candidate does not cover every document in the reference index.")
    with TemporaryDirectory(dir=output.parent) as temporary:
        staged = Path(temporary) / "candidate"
        save_index(index, chunks, staged)
        validated_index, validated_chunks = load_vector_store(staged)
        if validated_index.ntotal != len(chunks) or validated_chunks != chunks:
            raise ValueError("Candidate vector store failed round-trip validation.")
        staged.rename(output)
    return index.ntotal, len(sources)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build a separate FAISS index for review.")
    parser.add_argument("--documents", default="documents")
    parser.add_argument("--output", required=True)
    parser.add_argument("--reference", default=VECTOR_DIR)
    args = parser.parse_args()
    vectors, document_count = build_candidate(args.documents, args.output, args.reference)
    print(f"Validated candidate with {vectors} vectors across {document_count} documents.")
