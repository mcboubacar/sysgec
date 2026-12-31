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
COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv && uv sync --locked --no-dev
COPY app app
COPY alembic.ini alembic.ini
COPY alembic alembic
RUN sed -i \
        -e 's|^script_location = .*|script_location = /app/alembic|' \
        -e 's|^prepend_sys_path = .*|prepend_sys_path = /app|' \
        /app/alembic.ini
RUN useradd --system --uid 10001 --create-home sysgec \
    && mkdir -p /var/lib/beat \
    && chown -R sysgec:sysgec /app /var/lib/beat
USER sysgec
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
