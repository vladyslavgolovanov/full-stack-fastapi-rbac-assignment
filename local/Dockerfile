FROM ghcr.io/astral-sh/uv:0.9.26@sha256:9a23023be68b2ed09750ae636228e903a54a05ea56ed03a934d00fe9fbeded4b AS uv
FROM python:3.14-slim@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604 AS backend
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY backend/pyproject.toml backend/pyproject.toml
# No local project build; only the hash-checked, reviewed dkimpy setup.py may build.
COPY local/install_backend.py /app/install_backend.py
RUN python install_backend.py
ENV PATH="/app/.venv/bin:$PATH" PYTHONPATH=/app/backend PYTHONDONTWRITEBYTECODE=1
COPY backend /app/backend
WORKDIR /app/backend
USER 10001:10001
CMD ["fastapi", "run", "--host", "0.0.0.0", "--port", "8000"]

FROM oven/bun:1.3.12@sha256:8956c7667fa17beb6e3c664115e66bdacfe502da5d99603626e74c197bdef160 AS frontend
WORKDIR /app
COPY package.json bun.lock ./
COPY frontend/package.json frontend/package.json
COPY packages/react-email/package.json packages/react-email/package.json
RUN bun install --frozen-lockfile --ignore-scripts
COPY frontend frontend
WORKDIR /app/frontend
ENV VITE_API_URL="" LOCAL_API_PROXY=http://backend:8000
CMD ["bun", "run", "dev", "--host", "0.0.0.0"]


FROM mcr.microsoft.com/playwright:v1.64.1-noble@sha256:2f05f8a734509a7b3f26a912639488ee08f58a7b292d14d62271bcff9038768f AS browser
COPY --from=frontend /app /app
WORKDIR /app/frontend
ENV PLAYWRIGHT_BASE_URL=http://frontend:5173 API_URL=http://backend:8000
CMD ["node", "/app/node_modules/@playwright/test/cli.js", "test", "--config", "playwright.roles.config.ts"]
