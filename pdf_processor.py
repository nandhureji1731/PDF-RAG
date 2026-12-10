
import pymupdf
from pathlib import Path


def extract_text(pdf_path):
    pages = []

    with pymupdf.open(pdf_path) as document:
        for page_number, page in enumerate(document, start=1):
            text = page.get_text()

            page_data = {
                "source": Path(pdf_path).name,
                "page": page_number,
                "text": text
            }

            pages.append(page_data)

    return pages


if __name__ == "__main__":
    result = extract_text("documents/sample.pdf")

    print(f"Total pages: {len(result)}")
    print(result[1]["text"])
