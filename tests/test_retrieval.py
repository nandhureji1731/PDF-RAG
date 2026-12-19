from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import faiss
import numpy as np
import pymupdf

from multi_ingestion import build_candidate
from pdf_processor import extract_text
from retriever import load_vector_store, retrieve_documents
from text_chunker import create_chunks
from vector_store import save_index


class RetrievalTests(unittest.TestCase):
    def test_optional_table_extraction_preserves_column_labels(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "table.pdf"
            with pymupdf.open() as source:
                page = source.new_page()
                for x in (72, 180, 280):
                    page.draw_line((x, 72), (x, 150))
                for y in (72, 98, 124, 150):
                    page.draw_line((72, y), (280, y))
                for row, values in enumerate([("Part", "Voltage"), ("Cedar", "24 V"), ("Maple", "48 V")]):
                    for x, value in zip((80, 190), values):
                        page.insert_text((x, 90 + row * 26), value)
                source.save(path)
            with patch.dict("os.environ", {"RAG_PDF_TABLES": "1"}):
                page = extract_text(path)[0]
            self.assertEqual(page["page"], 1)
            self.assertIn("Table on page 1:", page["text"])
            markdown = page["text"].split("Table on page 1:", 1)[1]
            rows = [line.strip("|").split("|") for line in markdown.splitlines() if line.startswith("|")]
            headers = [cell.strip() for cell in rows[0]]
            part, voltage = headers.index("Part"), headers.index("Voltage")
            maple = next(row for row in rows[2:] if row[part].strip() == "Maple")
            self.assertEqual(maple[voltage].strip(), "48 V")

    def test_chunk_boundaries(self):
        pages = [{"source": "fixture.pdf", "page": 3, "text": "Alpha.\n\n218 mm x 136 mm. " + "A" * 50}]
        chunks = create_chunks(pages, 21, 5)
        self.assertEqual(chunks, create_chunks(pages, 21, 5))
        self.assertTrue(any("218" in chunk["text"].split() for chunk in chunks))
        self.assertTrue(any("A" * 50 in chunk["text"].split() for chunk in chunks))
        self.assertEqual({chunk["page"] for chunk in chunks}, {3})
        self.assertEqual(create_chunks([{"text": "  "}]), [])

    def test_hybrid_preserves_lexical_matches(self):
        index = faiss.IndexFlatIP(2)
        index.add(np.array([[0, 1], [1, 0]], dtype=np.float32))
        chunks = [
            {"chunk_id": 1, "source": "fixture.pdf", "page": 1, "text": "CODE-218"},
            {"chunk_id": 2, "source": "fixture.pdf", "page": 2, "text": "Generic setup"},
        ]
        with patch("retriever.generate_embeddings", return_value=[[1, 0]]):
            dense = retrieve_documents("CODE-218", index, chunks, mode="dense")
            hybrid = retrieve_documents("CODE-218", index, chunks, mode="hybrid", rerank=True)
        self.assertEqual([item["page"] for item in dense], [2])
        self.assertEqual(hybrid[0]["page"], 1)
        self.assertEqual(hybrid[0]["score"], 0)

    def test_candidate_preserves_reference(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            reference = root / "reference"
            save_index(faiss.IndexFlatIP(384), [], reference)
            original = (reference / "current").read_bytes()
            with pymupdf.open() as document:
                document.new_page().insert_text((72, 72), "Test value 218 mm")
                document.save(root / "fixture.pdf")
            with patch("ingestion.generate_embeddings", return_value=np.eye(1, 384, dtype=np.float32)):
                self.assertEqual(build_candidate(root, root / "candidate", reference), (1, 1))
            self.assertEqual((reference / "current").read_bytes(), original)
            _, chunks = load_vector_store(root / "candidate")
            self.assertEqual(chunks[0]["source"], "fixture.pdf")
            self.assertIn("document_hash", chunks[0])
            with self.assertRaises(ValueError):
                build_candidate(root, reference, reference)
