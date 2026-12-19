
import pymupdf
import os
from pathlib import Path


def extract_text(pdf_path):
    pages = []
    tessdata = os.getenv("RAG_OCR_TESSDATA")
    extract_tables = os.getenv("RAG_PDF_TABLES", "0") == "1"

    with pymupdf.open(pdf_path) as document:
        if not document.is_pdf:
            raise ValueError("Only PDF files are allowed")
        if document.needs_pass:
            raise ValueError("Password-protected PDFs are not supported.")
        for page_number, page in enumerate(document, start=1):
            text = page.get_text()
            if not text.strip() and tessdata:
                try:
                    ocr_page = page.get_textpage_ocr(
                        full=True,
                        dpi=150,
                        language=os.getenv("RAG_OCR_LANGUAGE", "eng"),
                        tessdata=tessdata,
                    )
                except (RuntimeError, ValueError) as error:
                    raise ValueError("OCR is unavailable. Check the configured Tesseract language data.") from error
                text = page.get_text(textpage=ocr_page)
            if extract_tables and text.strip():
                for table in page.find_tables().tables:
                    markdown = table.to_markdown().strip()
                    if markdown:
                        text += f"\n\nTable on page {page_number}:\n{markdown}\n"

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
    print(result[0])
