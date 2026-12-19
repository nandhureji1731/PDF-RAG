# RAG Studio architecture

## Retrieval

Both chat routes validate a question and read server-side history before saving the new user message. The memory window is limited to ten messages and 8,000 characters. Query rewriting resolves context when appropriate and falls back to the original question on failure. The original question and resolved query are passed alongside evidence. FAISS retrieves normalized MiniLM vectors, with three results and a 0.30 threshold by default. Optional BM25 and phrase reranking reuse the same document snapshot. Only the selected excerpts are sent to Gemini.

## Streaming and persistence

The POST endpoint returns UTF-8 server-sent events. It sends metadata, progress statuses, deltas, references, and a final done event. The final event includes the same answer and storage fields as the JSON endpoint plus server timings. A stream error emits an error event. The browser decodes network chunks incrementally, previews text, then applies the established sanitized Markdown renderer to the final response.

The user message is saved before generation. The assistant message and source rows commit in one transaction after Gemini finishes successfully. Stop uses AbortController and sends a separate cancellation command with the request UUID. Cancellation and answer persistence compete in SQLite. A recorded cancellation prevents a later assistant commit even if WSGI continues reading Gemini. A generation that committed first remains available in history. Provider failures and incomplete finishes leave the saved user question. A provider call already in progress can run until the server observes the disconnect or the call times out.

## SQLite schema

| Table | Contents |
| --- | --- |
| conversations | ID, title and creation and update timestamps |
| messages | ID, conversation foreign key, role, content and timestamp |
| message_sources | Message foreign key, filename, page, chunk ID and cosine similarity |
| chat_requests | Unique conversation and request UUID pair for submission and cancellation state |
| deleted_conversations | IDs of deleted conversations, retained to prevent legacy re-import |
| message_replies | Links a saved user message to its single committed assistant reply |

The app enables foreign keys per connection and uses WAL and transactional writes. The additive schema migrations are tracked through SQLite user version 4. A repeated UUID returns 409 for both chat routes and leaves the original attempt in place. Legacy callers may omit the ID. Retry validates and reuses the latest unanswered message and excludes it from the prior history sent to the query rewriter. The reply link is saved in the same transaction as the assistant message, sources and request completion. A conflicting link rolls back the later write. Deletion and recording the ID for the migration guard commit together. This guard applies to deletions made after the migration.

## Vector snapshots and recovery

The loader accepts the original `index.faiss` and `chunks.json` files. New saves build a separate, complete pair, then switch the current pointer with a single filesystem replace. The previous generations remain available for recovery. A rebuilt candidate is created separately and validated for dimension, alignment, round-trip metadata and reference document coverage. Before activation, back up the existing directory and run representative retrieval comparisons. To roll back a candidate, stop the app and relaunch with the previous `RAG_VECTOR_DIR`. Stored citations retain their original filename, page and numeric chunk reference. New chunks also include a content-derived key and a PDF digest in the index metadata.

New snapshots accumulate on disk. Review and manage their retention as part of maintenance with the service stopped. Preserve the active snapshot and any snapshots required for rollback. Historical source records are independent of snapshot retention.
