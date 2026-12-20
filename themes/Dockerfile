FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 MODEL_DIR=/models DATA_DIR=/data
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY themes.py service.py ./
# The embedding model (~220 MB) ships in the image, so the service works without downloading at start
RUN python -c "import themes; themes.load_embedder()" && chmod -R a+rX /models
# Use only the copy in the image, never the network
ENV HF_HUB_OFFLINE=1

RUN useradd --uid 10001 themes && mkdir -p /data && chown themes /data
USER themes
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=60s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/themes/health')"
CMD ["python", "service.py"]
