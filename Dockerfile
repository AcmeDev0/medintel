FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    APP_HOST=0.0.0.0 \
    RESEARCH_MODEL_DIR=/opt/medintel-model

WORKDIR /app

# Create non-root runtime user and persistent data directory
RUN groupadd -r appuser && \
    useradd -r -g appuser -m -d /home/appuser appuser && \
    mkdir -p /app/data/chroma_db /app/data/documents && \
    chown -R appuser:appuser /app

# Install pinned Python dependencies (wheels only; avoids shipping compiler toolchain)
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy application source
COPY --chown=appuser:appuser app/ ./app/
COPY --chown=appuser:appuser templates/ ./templates/
COPY --chown=appuser:appuser static/ ./static/
COPY --chown=appuser:appuser main.py ./main.py
COPY corpus/manifest.csv corpus/phase8.jsonl corpus/phase9.jsonl corpus/pilot-questions.txt ./corpus/
COPY docs/phase9-results.json ./docs/

COPY scripts/ ./scripts/
RUN python -m scripts.setup_research_model && chmod -R a+rX /opt/medintel-model

USER appuser

VOLUME ["/app/data"]

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/ready', timeout=3)" || exit 1

CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port \"$PORT\" --no-access-log"]
