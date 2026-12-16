from pathlib import Path
import numpy as np

from ingestion import ingest_document
from vector_store import create_index, save_index


def ingest_all_documents(folder_path="documents"):

    folder = Path(folder_path)

    pdf_files = sorted(folder.glob("*.pdf"))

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


if __name__ == "__main__":

    chunks, embeddings = ingest_all_documents()

    index = create_index(embeddings)

    save_index(index, chunks)

    print("\nMultiple-document ingestion completed")

    print("Total documents:", len({
        chunk["source"] for chunk in chunks
    }))

    print("Total chunks:", len(chunks))
    print("Embedding shape:", embeddings.shape)
    print("Total vectors:", index.ntotal)