FROM node:22-slim AS web
WORKDIR /web
RUN npm install -g pnpm@10.32.1
COPY frontend/package.json frontend/pnpm-lock.yaml frontend/pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY frontend/css ./css
COPY frontend/src ./src
COPY frontend/ui ./ui
COPY frontend/tsconfig.json frontend/vite.config.ts ./
RUN pnpm build

# ── Build stage ───────────────────────────────────────────────────────────────
FROM python:3.11-slim AS builder

WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt


# ── Runtime stage ─────────────────────────────────────────────────────────────
FROM python:3.11-slim

LABEL maintainer="Ticket Triage System"
LABEL description="AI-powered Azure DevOps ticket quality evaluation"

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /install /usr/local

# Copy application code
COPY app/      ./app/
COPY frontend/index.html ./frontend/
COPY frontend/js ./frontend/js
COPY frontend/css ./frontend/css
COPY --from=web /web/dist ./frontend/dist

# Non-root user for security
RUN adduser --disabled-password --gecos "" appuser && chown -R appuser /app
USER appuser

EXPOSE 8000
EXPOSE 11434

# Tini-less but still correct signal handling with uvicorn
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
