FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/ai-service/axe1 \
    OMP_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    OMP_THREAD_LIMIT=1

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

COPY ai-service/axe1/requirements-service.txt /app/ai-service/axe1/requirements-service.txt
RUN pip install --no-cache-dir --retries 10 --timeout 120 \
        --index-url https://pypi.org/simple \
        -r /app/ai-service/axe1/requirements-service.txt

COPY ai-service/axe1 /app/ai-service/axe1

RUN useradd --create-home --uid 10002 axe1 \
    && mkdir -p /app/data/axe1 \
    && chown -R axe1:axe1 /app/ai-service/axe1 /app/data

USER axe1
EXPOSE 7860
CMD ["sh", "-c", "exec uvicorn service_http:app --host 0.0.0.0 --port \"${PORT:-7860}\" --proxy-headers"]
