# Multi-stage hardened Dockerfile for OBSERVOX
# Base: Official Python 3.11 Slim Bookworm
FROM python:3.11-slim-bookworm AS base

# Prevent Python from writing .pyc files and enable unbuffered logging
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DEBIAN_FRONTEND=noninteractive \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH="/app/src:${PYTHONPATH}"

# Install system dependencies required for OpenCV, Audio processing, and FFmpeg
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    ffmpeg \
    libgl1 \
    libglib2.0-0 \
    portaudio19-dev \
    curl \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Create non-privileged user and group (Least Privilege Principle)
RUN groupadd -g 10001 appgroup && \
    useradd -u 10001 -g appgroup -s /bin/bash -m appuser

# Set working directory
WORKDIR /app

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code and configuration
COPY . .

# Create required operational directories and assign ownership to appuser
RUN mkdir -p /app/data/models /app/data/sessions /app/data/samples /app/models /app/experiments /app/model_registry /app/logs /app/exports && \
    chown -R appuser:appgroup /app

# Switch to non-root execution
USER 10001:10001

# Expose FastAPI backend REST API port
EXPOSE 8000

# Configure container healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health || exit 1

# Default execution starts the FastAPI backend API service
CMD ["uvicorn", "observox.api.app:app", "--app-dir", "src", "--host", "0.0.0.0", "--port", "8000"]
