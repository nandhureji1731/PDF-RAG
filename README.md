# RAG Studio

RAG Studio answers questions over uploaded PDFs. It retrieves evidence from a local FAISS index, streams Gemini responses with page references, and stores conversations in SQLite. The browser interface supports document management, separate conversations, and stopping an in-progress response.

![RAG Studio with a synthetic PDF citation](docs/rag-studio.png)

## Start on Windows

Use Python 3.12 and PowerShell. An existing working environment can be reused.

```powershell
py -3.12 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

Set `GEMINI_API_KEY` in a local `.env` file or the process environment. Keep the credential out of Git. Run `.venv/Scripts/python.exe app.py` and open [RAG Studio](http://127.0.0.1:5000). The first embedding operation may need network access to download the MiniLM model. A cached model can be used with `HF_HUB_OFFLINE=1`.

Upload a PDF from the Knowledge Base panel. Indexed documents remain available across restarts. To OCR scanned pages locally, set `RAG_OCR_TESSDATA` to a folder containing the Tesseract language data. `RAG_OCR_LANGUAGE` defaults to `eng`. OCR runs on pages without extracted text. Set `RAG_PDF_TABLES=1` to include Markdown from detected tables alongside the PDF's extracted text. That option takes effect during ingestion or an index rebuild.

## Architecture

```mermaid
flowchart LR
    Browser --> Flask
    Flask --> SQLite
    Flask --> RAG
    RAG --> FAISS
    RAG --> Gemini
    Gemini -->|text fragments| Flask
    Flask -->|server-sent events| Browser
```

PyMuPDF extracts page text. Sentence Transformers encodes chunks into normalized, 384-dimensional CPU embeddings. Flask shares a retrieval and prompt preparation path between JSON and streaming chat. See [Architecture](ARCHITECTURE.md) for the schema, stream lifecycle and index recovery.

## API

| Method and path | Purpose |
| --- | --- |
| GET / | App UI |
| GET /api/health | Server and index counts |
| GET /healthz | Minimal liveness status |
| GET /api/database/health | SQLite status |
| GET /api/documents | Indexed document statistics |
| POST /api/upload | Index a multipart PDF in the `file` field |
| DELETE /api/documents/<filename> | Remove a document |
| GET, POST /api/conversations | List or create conversations |
| GET, PATCH, DELETE /api/conversations/<id> | Read, rename or delete a conversation |
| POST /api/conversations/migrate | Import legacy browser conversations |
| POST /api/chat | Chat with a JSON response |
| POST /api/chat/stream | Chat with an SSE response |
| POST /api/chat/stream/cancel | Cancel a saved chat attempt by conversation ID and request UUID |

Chat accepts `question`, optional `conversation_id`, and optional `history` for stateless callers. With a conversation ID, a caller may supply a UUID `request_id`. Submitting the same UUID under that conversation again returns 409. Refresh conversation history after an uncertain outcome. Each POST is issued once by the browser.

For a failed or stopped response, **Retry answer** uses the latest saved user message. Streaming clients can do the same by sending its ID as `retry_message_id` with a fresh `request_id`. The server checks the conversation, message, and original question. Concurrent attempts can save only one assistant reply for that message.

Conversation lists and message history accept optional `limit` and `offset` query parameters. A paginated response includes `pagination.next_offset`, which is null on the final page. Existing callers can omit both parameters to receive the full result.

## Retrieval and evaluation

Dense retrieval is the default. Set `RAG_RETRIEVAL_MODE=hybrid` for BM25 plus dense reciprocal rank fusion. Set `RAG_RERANK=1` for optional phrase prioritization and deduplication within the candidate list. Source similarity scores are cosine similarities.

```powershell
.venv/Scripts/python.exe -m unittest discover -s tests
node --test tests/stream.test.cjs
.venv/Scripts/python.exe -m evaluation.run
.venv/Scripts/python.exe -m evaluation.run --live-generation
```

The evaluation generates four synthetic PDFs with eight labeled pages. It runs ten retrieval questions, including two comparisons where two pages must be found. All three ranking modes achieved Precision@3 of 0.40 and Recall@3, Hit Rate@3, nDCG@3, and MRR of 1.0. Mean retrieval times were 12.52 ms dense, 11.15 ms hybrid, and 11.40 ms reranked. Cold index construction took 6.63 s including model loading. The optional live run found the expected text and citations on four answerable queries, including a conversational follow-up. The fifth query correctly identified missing warranty information. These checks use a small fixture and do not establish a ranking advantage or general faithfulness.

To rebuild independently of the active data, run `python -m multi_ingestion --documents documents --output candidate-index`. The destination must be a new directory and the candidate must cover all documents in the reference index. Evaluate it before setting `RAG_VECTOR_DIR` to the candidate and restarting.

## Local deployment

Waitress provides a WSGI entry point for Windows and Linux. Use one server process because FAISS snapshots are held in process memory. [Waitress release on PyPI](https://pypi.org/project/waitress/3.0.2/)

```powershell
.venv/Scripts/waitress-serve.exe --listen=127.0.0.1:8000 --threads=4 --channel-timeout=180 app:app
docker build -t rag-studio .
docker run --rm -p 127.0.0.1:8000:8000 --env-file .env --mount source=rag-studio,target=/storage rag-studio
```

The container starts with separate storage. `RAG_DATA_DIR`, `RAG_DOCUMENT_DIR` and `RAG_VECTOR_DIR` can point to compatible directories. For a back-up, stop the service and copy the SQLite data directory, documents, and complete vector-store directory, including its snapshots and current pointer. If using a reverse proxy, disable SSE buffering and allow sufficient upstream time for retrieval and Gemini.

The [loopback NGINX profile](deploy/nginx.conf) uses port 8080 and forwards to Waitress on port 8000. The browser smoke test accepts an optional `--nginx` path and verifies progressive delivery, Stop and Retry through the proxy. The profile applies request and upload limits and passes SSE without buffering. [NGINX proxy module reference](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)

## Docker Compose with HTTPS

Use [compose.yaml](compose.yaml) with Linux containers. It starts Waitress and NGINX, persists SQLite, uploaded PDFs, vectors and the model cache in a named volume, and publishes only the HTTPS port. NGINX forwards to Waitress over loopback and replaces the incoming forwarded protocol header.

Create a local deployment environment file outside Git using these keys. Place the CA-issued certificate chain and its private key in the directory given by `RAG_TLS_DIR`. The files must be named `fullchain.pem` and `privkey.pem`.

```dotenv
RAG_HOST=rag.example.com
RAG_TLS_DIR=/path/to/tls
RAG_HTTPS_BIND=127.0.0.1
RAG_HTTPS_PORT=8443
RAG_OWNER_USERNAME=your-owner-name
RAG_OWNER_PASSWORD=your-private-password
GEMINI_API_KEY=your-private-key
```

```bash
docker compose --env-file /path/to/rag-deploy.env up --build --wait -d
```

For a production hostname, configure DNS and bind the HTTPS port to the intended interface. Keep TLS keys and the environment file restricted to the deployment host. The certificate must match `RAG_HOST`. Forward traffic only to the HTTPS port. After certificate renewal, restart the proxy to load the new certificate. [NGINX HTTPS documentation](https://nginx.org/en/docs/http/configuring_https_servers.html)

For free hosting with persistent storage, an Oracle Cloud Always Free Ampere A1 Linux VM can run this Compose profile if capacity is available in the account's home region. Select Always Free-eligible resources and start the app with an empty named volume. Oracle may reclaim idle compute instances, so plan for backups of any data you add on the host. [Oracle Always Free resource limits](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)

A public IP can also serve as `RAG_HOST` with a trusted IP-address certificate. Let's Encrypt's IP certificates require automatic renewal because they expire after roughly six days. Configure the renewal hook to copy the certificate and key into `RAG_TLS_DIR` as regular files and reload the proxy. Mounting only Certbot's symlink directory would leave the targets outside the container. [Let's Encrypt IP certificates](https://letsencrypt.org/2026/03/11/shorter-certs-certbot)

## Source-only GitHub release

The release exporter includes this README, the app, deployment configuration, tests, and a synthetic screenshot. It reads an explicit allowlist and checks selected content for common key formats, PDF and SQLite signatures. The archive contains no Git history.

```powershell
.venv/Scripts/python.exe scripts/export_release.py .release/rag-studio-source.zip
```

Initialize a fresh Git repository from the extracted archive before publishing. The existing repository tracks PDFs and generated FAISS files in its history. The GitHub workflow builds the Linux image and checks owner authentication and SSE through HTTPS using a temporary certificate and an empty workspace.

Keep the server bound to localhost for local use. For a single-owner deployment, set both `RAG_OWNER_USERNAME` and `RAG_OWNER_PASSWORD` to enable HTTP Basic authentication for the workspace. Owner mode limits chat requests to 12 per minute by default, configurable with `RAG_GENERATION_LIMIT_PER_MINUTE`. The minimal `/healthz` probe remains available. For a non-local hostname, use HTTPS and configure `RAG_TRUSTED_HOSTS` and the WSGI server's trusted proxy settings so Flask receives the correct scheme. Keep the backend private and configure proxy limits for sign-in attempts and uploads.

The app has one shared knowledge base and conversation store. Multi-user deployment requires account authorization and per-user isolation. Treat PDF excerpts sent to Gemini as outbound data and use authorized documents. See [Project Status](PROJECT_STATUS.md) for verification and outstanding work.
