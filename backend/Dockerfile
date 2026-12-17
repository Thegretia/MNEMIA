FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

RUN apt-get update \
    && apt-get install --no-install-recommends -y poppler-utils tesseract-ocr tesseract-ocr-eng tesseract-ocr-fra \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY . /app/backend
RUN useradd --create-home --uid 10001 mnemia \
    && mkdir -p /app/backend/var/documents \
    && chown -R mnemia:mnemia /app/backend/var \
    && chmod +x /app/backend/entrypoint.sh

USER mnemia
EXPOSE 8000

ENTRYPOINT ["/app/backend/entrypoint.sh"]
