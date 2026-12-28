FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY app ./app
COPY migrations ./migrations
EXPOSE 8000
CMD ["sh", "-c", "uv run --no-dev uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8000}"]
