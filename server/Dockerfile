FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /usr/local/bin/uv
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY app ./app
COPY migrations ./migrations
RUN useradd --system --uid 10001 --create-home --home-dir /home/snooplog snooplog \
    && mkdir -p /tmp/uv-cache \
    && chown -R snooplog:snooplog /srv /tmp/uv-cache /home/snooplog
ENV UV_CACHE_DIR=/tmp/uv-cache
USER snooplog
EXPOSE 8000
CMD ["sh", "-c", "uv run --no-dev uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8000}"]
