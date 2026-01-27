# Multi-stage build for Solana DeFi Price Prediction Agent

# Stage 1: Build frontend
FROM node:20-alpine AS frontend-builder

WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Python application
FROM python:3.10-slim AS production

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    gosu \
    && rm -rf /var/lib/apt/lists/*

# Install Poetry
RUN pip install poetry==1.7.1

# Copy dependency files
COPY pyproject.toml poetry.lock* ./

# Install dependencies (no dev dependencies, no virtualenv)
RUN poetry config virtualenvs.create false \
    && poetry install --no-interaction --no-ansi --no-dev

# Copy application code
COPY core/ ./core/
COPY cli/ ./cli/
COPY backend/ ./backend/
COPY config.yaml ./

# Copy built frontend
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# Create non-root user and directories with proper permissions
RUN useradd --create-home --shell /bin/bash appuser \
    && mkdir -p /app/logs \
    && mkdir -p /home/appuser/.cache/huggingface \
    && chown -R appuser:appuser /app \
    && chown -R appuser:appuser /home/appuser/.cache

# Set HuggingFace cache directory
ENV HF_HOME=/home/appuser/.cache/huggingface

# Copy entrypoint script
COPY deploy/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/api/status || exit 1

# Use entrypoint to fix permissions then drop to appuser
ENTRYPOINT ["/entrypoint.sh"]

# Default command - run the API server
CMD ["uvicorn", "backend.api:app", "--host", "0.0.0.0", "--port", "8000"]
