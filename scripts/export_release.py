"""Create a source-only release ZIP using an explicit path allowlist."""

import argparse
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent.parent
RELEASE_FILES = """
.dockerignore
.github/workflows/rag-checks.yml
.gitignore
ARCHITECTURE.md
CHANGELOG.md
Dockerfile
PROJECT_STATUS.md
README.md
app.py
compose.yaml
conversation_memory.py
conversation_migration.py
conversation_repository.py
conversation_routes.py
database.py
deploy/nginx.conf
deploy/nginx-https.conf
docs/rag-studio.png
document_manager.py
embeddings.py
evaluation/run.py
hybrid_search.py
ingestion.py
llm.py
llm_stream.py
main.py
multi_ingestion.py
pdf_processor.py
prompt_builder.py
query_rewriter.py
rag_pipeline.py
requirements.txt
retriever.py
scripts/export_release.py
semantic_search.py
similarity.py
static/css/style.css
static/favicon.svg
static/js/conversation.js
static/js/conversation_api.js
static/js/conversation_migration.js
static/js/conversation_store.js
static/js/script.js
templates/index.html
tests/browser_smoke.py
tests/stream.test.cjs
tests/test_chat.py
tests/test_retrieval.py
text_chunker.py
vector_store.py
""".split()

SENSITIVE_CONTENT = re.compile(
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"
    rb"|AIza[0-9A-Za-z_-]{35}"
    rb"|gh[pousr]_[0-9A-Za-z]{36,}"
    rb"|github_pat_[0-9A-Za-z_]{20,}"
)


def export(destination):
    entries = []
    for name in RELEASE_FILES:
        path = ROOT / name
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"Expected a regular source file at {name}")
        contents = path.read_bytes()
        if contents.startswith((b"%PDF-", b"SQLite format 3\x00")) or SENSITIVE_CONTENT.search(contents):
            raise ValueError(f"Excluded content detected in {name}")
        entries.append((name, contents))
    with ZipFile(destination, "x", compression=ZIP_DEFLATED) as archive:
        for name, contents in entries:
            archive.writestr(name, contents)
    return len(entries)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    print(f"Exported {export(args.output)} approved paths.")
