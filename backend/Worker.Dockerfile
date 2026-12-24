FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    OMP_NUM_THREADS=1 \
    MKL_NUM_THREADS=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tesseract-ocr \
        tesseract-ocr-eng \
        tesseract-ocr-fra \
        libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && tesseract --list-langs 2>/dev/null | grep -Fxq fra

COPY backend/requirements.txt /app/backend/requirements.txt
COPY backend/worker-requirements.txt /app/backend/worker-requirements.txt
RUN pip install --no-cache-dir --retries 10 --timeout 120 \
        --index-url https://download.pytorch.org/whl/cpu \
        torch==2.14.1 torchvision==0.29.2

RUN pip install --no-cache-dir --retries 10 --timeout 120 \
        --index-url https://pypi.org/simple \
        -r /app/backend/requirements.txt \
        -r /app/backend/worker-requirements.txt

COPY backend /app/backend
COPY ai-service/axe1 /app/ai-service/axe1

RUN useradd --create-home --uid 10001 mnemia \
    && mkdir -p /app/backend/var/documents /app/backend/var/axe1 \
    && chown -R mnemia:mnemia /app/backend/var \
    && chmod +x /app/backend/entrypoint.sh

USER mnemia
WORKDIR /app
ENTRYPOINT ["/app/backend/entrypoint.sh"]
CMD ["celery", "-A", "backend.worker:celery_app", "worker", "--loglevel=INFO", "--concurrency=1", "--prefetch-multiplier=1"]
