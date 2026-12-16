FROM ghcr.io/astral-sh/uv:latest AS uv
FROM python:3.12-slim
COPY --from=uv /uv /bin/uv
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
ENV PATH="/srv/.venv/bin:$PATH" PYTHONPATH=/srv
COPY . .
CMD ["uvicorn","app.api:app","--host","0.0.0.0","--no-access-log"]
