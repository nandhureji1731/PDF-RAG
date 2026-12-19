FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    RAG_DATA_DIR=/storage/data RAG_DOCUMENT_DIR=/storage/documents \
    RAG_VECTOR_DIR=/storage/vector_db HF_HOME=/storage/model-cache

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 rag \
    && mkdir -p /storage/data /storage/documents /storage/vector_db /storage/model-cache \
    && chown -R rag:rag /storage

COPY requirements.txt .
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 \
    && pip install --no-cache-dir -r requirements.txt
COPY *.py ./
COPY templates/ templates/
COPY static/ static/

USER rag
EXPOSE 8000
HEALTHCHECK CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/healthz', timeout=5).close()"]
CMD ["waitress-serve", "--listen=0.0.0.0:8000", "--threads=4", "--channel-timeout=180", "app:app"]
