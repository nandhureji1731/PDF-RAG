
from hashlib import sha256
import re

from pdf_processor import extract_text

TOKEN = re.compile(r"\S+")
PARAGRAPH_BREAK = re.compile(r"\n[ \t]*\n")


def create_chunks(pages, chunk_size=500, chunk_overlap=100):
    chunks = []

    if not 0 <= chunk_overlap < chunk_size:
        raise ValueError("Invalid chunk size or overlap")

    for page_data in pages:
        text = page_data["text"]
        tokens = list(TOKEN.finditer(text))
        first = 0
        while first < len(tokens):
            start = tokens[first].start()
            last = first
            while last + 1 < len(tokens) and tokens[last + 1].end() - start <= chunk_size:
                last += 1

            if last + 1 < len(tokens):
                minimum_end = start + max(chunk_size // 2, chunk_overlap + 1)
                sentence_end = None
                for candidate in range(last, first, -1):
                    token = tokens[candidate]
                    if token.end() < minimum_end:
                        break
                    if PARAGRAPH_BREAK.search(text[token.end():tokens[candidate + 1].start()]):
                        last = candidate
                        break
                    if sentence_end is None and token.group().endswith((".", "?", "!")):
                        sentence_end = candidate
                else:
                    if sentence_end is not None:
                        last = sentence_end

            end = tokens[last].end()
            chunk_text = text[start:end]
            identity = f"{page_data['source']}\0{page_data['page']}\0{start}\0{chunk_text}"

            chunk_data = {
                "chunk_id": len(chunks) + 1,
                "source": page_data["source"],
                "page": page_data["page"],
                "text": chunk_text,
                "chunk_key": sha256(identity.encode("utf-8")).hexdigest(),
            }

            chunks.append(chunk_data)

            if last + 1 == len(tokens):
                break
            next_first = last + 1
            while next_first > first + 1 and tokens[next_first - 1].start() >= end - chunk_overlap:
                next_first -= 1
            first = next_first

    return chunks


if __name__ == "__main__":
    pages = extract_text("documents/sample.pdf")

    chunks = create_chunks(pages)

    print(f"Total pages: {len(pages)}")
    print(f"Total chunks: {len(chunks)}")

    print("\nFirst chunk:")
    print(chunks[0])
