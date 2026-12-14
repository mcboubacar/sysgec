FROM python:3.12-slim
WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ghostscript \
        pngquant \
        qpdf \
        tesseract-ocr \
        tesseract-ocr-ara \
        tesseract-ocr-fra \
        unpaper \
    && rm -rf /var/lib/apt/lists/*
ENV PATH="/app/.venv/bin:${PATH}"
COPY pyproject.toml .
RUN pip install --no-cache-dir uv && uv sync --no-dev
COPY app app
COPY alembic.ini alembic.ini
COPY alembic alembic
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
