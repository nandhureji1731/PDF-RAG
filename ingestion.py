
from hashlib import file_digest

from pdf_processor import extract_text
from text_chunker import create_chunks
from embeddings import generate_embeddings


def ingest_document(pdf_path):

    pages = extract_text(pdf_path)

    chunks = create_chunks(pages)
    if not chunks:
        raise ValueError("The PDF contains no extractable text.")

    with open(pdf_path, "rb") as document:
        content_hash = file_digest(document, "sha256").hexdigest()
    for chunk in chunks:
        chunk["document_hash"] = content_hash

    texts = [chunk["text"] for chunk in chunks]

    embeddings = generate_embeddings(texts)

    return chunks, embeddings


if __name__ == "__main__":

    chunks, embeddings = ingest_document(
        "documents/sample.pdf"
    )

    print("Total chunks:", len(chunks))
    print("Embedding shape:", embeddings.shape)
    print("Embedding data type:", embeddings.dtype)

    print("\nFirst chunk:")
    print(chunks[0])

    print("\nFirst 10 embedding values:")
    print(embeddings[0][:10])

    print("\nTotal embedding memory:")
    print(embeddings.nbytes, "bytes")
