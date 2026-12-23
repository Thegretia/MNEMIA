FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tesseract-ocr \
        tesseract-ocr-eng \
        tesseract-ocr-fra \
    && rm -rf /var/lib/apt/lists/* \
    && tesseract --list-langs 2>/dev/null | grep -Fxq fra

COPY requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir --index-url https://pypi.org/simple -r /app/backend/requirements.txt

# Modèle d'embedding préchargé dans l'image (hors ligne ensuite, démarrage à froid plus court).
# Un échec réseau ne casse pas le build : le modèle sera alors téléchargé au premier usage.
ARG FASTEMBED_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
RUN mkdir -p /app/backend/var/models/fastembed \
    && python -c "from fastembed import TextEmbedding; TextEmbedding(model_name='${FASTEMBED_MODEL}', cache_dir='/app/backend/var/models/fastembed', threads=1)" \
    || echo "Préchargement du modèle FastEmbed ignoré."
COPY . /app/backend
RUN useradd --create-home --uid 10001 mnemia \
    && mkdir -p /app/backend/var/documents /app/backend/var/models/fastembed \
    && chown -R mnemia:mnemia /app/backend/var \
    && chmod +x /app/backend/entrypoint.sh

USER mnemia
EXPOSE 8000

ENTRYPOINT ["/app/backend/entrypoint.sh"]
CMD ["sh", "-c", "exec uvicorn backend.api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
