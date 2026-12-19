# RAG Studio project status

## Verified baseline

The repository was audited on the existing dirty working tree. The original SQLite file was inspected read-only. It contained 3 conversations, 37 messages, and 43 source references. The FAISS index had 86 vectors across 4 documents, with 384 dimensions and matching metadata. A temporary-database smoke test passed for the home page, API health, document list, conversation list, database health and legacy JSON chat. Test discovery before the changes found zero automated tests.

The local environment uses Python 3.12.10 and google-genai 3.9.0. Existing application changes were retained. The active SQLite database, PDFs, and FAISS files were excluded from integration and benchmark runs.

## Development report

| Stage | Findings and implementation | Verification |
| --- | --- | --- |
| Repository audit | Inspected Flask routes, browser modules, SQLite schema and FAISS metadata. Git tracks existing PDFs, FAISS files and some bytecode. | Baseline smoke on a temporary SQLite database passed. |
| Gemini and RAG streaming | Used the existing model and SDK client. Added upstream cleanup and finish checks. Both chat routes share conversation memory, retrieval and prompt preparation. | Live wrapper smoke succeeded. Fixture tests cover empty, truncated and failed upstream streams. |
| SSE and browser chat | Added progress, delta and completion events, progressive text previews, stop control, final Markdown rendering, source cards and sidebar refresh. | Live Flask SSE returned two deltas and a cited answer. Node tests verified byte-split UTF-8, CRLF, error events and truncation. |
| SQLite persistence and recovery | Assistant answers and sources commit after successful generation. The user message persists on failure. Optional request UUIDs are reserved transactionally with the user message. Stop records cancellation so a provider response that arrives afterward cannot commit. | Tests verify success, duplicate request rejection, cleanup on iterator close, and cancellation before persistence. |
| Chunking, ingestion and rebuilding | Added paragraph and sentence preferences, word boundaries, PDF validation and content digests. Candidate rebuilds use a separate path. Vector data and metadata activate through one filesystem pointer. | Synthetic PDF rebuild and round-trip test passed. The active index was kept in its original format and directory. |
| Retrieval and grounding | Added optional BM25 fusion and phrase-aware reranking. Kept dense retrieval as the default. Preserved the original question through retrieval rewriting and supplied explicit citation instructions. | Six synthetic questions exercised the three ranking modes with the actual CPU encoder. All ranked the expected page first. One live answer included its expected citation. |
| Security and deployment preparation | Added local host and origin checks, security headers, an exclusive upload write, a local WSGI entry point and container files. | The automated suite covers the origin guard and request deduplication. Docker and public deployment require separate verification. |

## Measured results

- Sixteen Python regression tests and two Node tests passed.
- Waitress 3.0.2 installed in a temporary directory and passed a localhost health check.
- Headless Chrome verified progressive rendering, the expandable source card, conversation search, and Stop. The test confirmed that the cancelled attempt had only its user message after the server finished. The README screenshot uses the same synthetic fixture.
- A live synthetic Flask SSE query with the configured model produced the expected value and citation and saved one complete assistant message. Flask measured 1,496 ms to its first text fragment and 1,555 ms through persistence for that run. These are server-side measurements.
- The six-question evaluation had Recall@3 and MRR of 1.0 for each mode. Mean retrieval times were 10.54 ms dense, 10.22 ms hybrid, and 9.91 ms reranked. The three guarded live generation checks found the expected answer text and citation in each response.
- An advisory scan of 78 application dependency pins, including the transitive dependencies resolved in the Windows environment, returned no known vulnerabilities.

## Follow-up release preparation

- Added single-owner authentication, chat rate limiting, and a minimal liveness endpoint. Tests checked that protected routes require a credential and the generation limit returns HTTP 429.
- Added optional conversation and message pagination without changing the unpaginated response. Tested page boundaries, filtering source rows to the relevant messages, and input validation.
- Added transactional deleted-conversation tracking so re-importing a legacy archive skips conversations deleted after migration. Tested the delete and re-import sequence on temporary SQLite.
- Added app-styled rename and delete dialogs. Headless Chrome verified rename, cancel-delete, and confirmed deletion alongside streaming and Stop on synthetic data.
- Added opt-in OCR for scanned pages. PyMuPDF recovered the expected text from a raster-only synthetic PDF using temporary English language data.
- Added regression coverage for following up with existing conversation history and for an empty retrieval completing without a Gemini request.
- Added a GitHub Actions workflow for Linux container build, Python regressions, browser stream parser checks, and a localhost Waitress smoke test. The workflow has not run on a Linux runner.

## Local release verification

- Retry reuses the unanswered user message. A unique reply link prevents overlapping attempts from committing two answers to the same question. Chrome verified Retry after a reload, as well as progressive streaming and cancellation through loopback NGINX 1.31.11. The browser measured 60 ms to the first text on the last run with a simulated provider. This is a local proxy check, separate from live Gemini latency.
- Optional table extraction preserved the trial PDF's column headings and voltage values in Markdown. The regression suite now has 19 passing Python tests and two passing JavaScript tests.
- A temporary copy of the existing SQLite database upgraded from schema version 0 to 4. Repeat initialization kept record counts, foreign keys and the SQLite integrity check intact. The active database file was verified unchanged.
- The expanded synthetic evaluation ran ten retrieval cases over eight pages, with two comparisons that each required two source pages. Dense, hybrid and reranked retrieval each reached Recall@3 and nDCG@3 of 1.0. Four answerable live cases, including a follow-up, returned the expected text and citations. A fifth case acknowledged missing warranty information. The dataset remains a small regression fixture.
- A current-library candidate is available under `data/candidate-current-library`. The current index and candidate both contain 42 vectors covering five source-page pairs. Both found all three expected documents in the local Top-3 smoke check. The active index was left in place. An older candidate predates the change to the document library and should not be activated.

## Docker, HTTPS and GitHub preparation

- Added a Docker Compose profile with NGINX TLS termination, mandatory owner credentials, isolated Waitress loopback, and separate named storage. The standalone Compose client validated the configuration. The [x64 Linux workflow](https://github.com/nandhureji1731/PDF-RAG/actions/runs/50474459929) built the image, ran Python regressions in it, started the Compose stack and passed authenticated TLS and SSE checks.
- Tested the HTTPS proxy profile with NGINX 1.31.11 and Waitress using a temporary certificate and synthetic data. The test verified certificate validation, HSTS, an HTTP 401 without credentials, trusted HTTPS forwarding and authenticated SSE delivery. The GitHub workflow repeats the Compose HTTPS test on Linux.
- The [ARM64 Linux job](https://github.com/nandhureji1731/PDF-RAG/actions/runs/50474819859) passed the image build, container regression tests, Compose startup and authenticated HTTPS streaming.
- Added a source-only release exporter. The archive includes README.md, application code, tests, deployment configuration, and a synthetic screenshot. It has no Git history, user PDFs, databases, FAISS index files, chunk metadata, or deployment secrets.
- Published the isolated source tree to [codex/source-only-release](https://github.com/nandhureji1731/PDF-RAG/tree/codex/source-only-release). The source-only checkout has no parent from the original repository. The existing public main branch had seven document or index paths before this upload. Its visibility and history were left in place.

## Release work still open

- Cloud hosting is deferred at the owner's request. A future deployment will start with an empty named volume. Public HTTPS on a production host remains unverified. The local and CI HTTPS checks used test certificates.
- Keep the deployment single-owner unless multi-user authorization and tenant isolation are added and tested. Wider release validation would also need representative load, document layouts and labeled examples beyond the synthetic fixture.
- The original branch and history still track private PDFs and index data. Publish only the source-only checkout and keep the old history separate from that branch.
