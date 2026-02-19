# Multi-stage build for smaller production image
FROM python:3.11-slim AS builder

# Install system dependencies for building Python packages
# cmake and git are required for zxing-cpp (barcode detection)
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    python3-dev \
    cmake \
    git \
    && rm -rf /var/lib/apt/lists/*

# Install Poetry
RUN pip install poetry==1.8.0

# Set working directory
WORKDIR /app

# Copy dependency files
COPY pyproject.toml poetry.lock* ./

# Install dependencies (without dev dependencies)
RUN poetry config virtualenvs.create false \
    && poetry install --without dev --no-interaction --no-ansi

# Production stage
FROM python:3.11-slim

# Install runtime dependencies for OpenCV, image processing, and Tesseract OCR
RUN apt-get update && apt-get install -y \
    libglib2.0-0 \
    libgl1 \
    libgomp1 \
    tesseract-ocr \
    tesseract-ocr-deu \
    tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for security
RUN useradd -m -u 1000 appuser && \
    mkdir -p /app/data /app/logs /app/input /app/output && \
    chown -R appuser:appuser /app

# Set working directory
WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application code
COPY --chown=appuser:appuser src/ ./src/
COPY --chown=appuser:appuser examples/ ./examples/

# Switch to non-root user
USER appuser

# Set environment variables
ENV PYTHONPATH=/app/src:$PYTHONPATH \
    PYTHONUNBUFFERED=1 \
    LOG_LEVEL=INFO \
    LOG_FORMAT=json \
    FILESYSTEM_TYPE=local \
    LOCAL_INPUT_DIR=/app/input \
    LOCAL_OUTPUT_DIR=/app/output \
    OMP_THREAD_LIMIT=1

# Expose FastAPI port
EXPOSE 8000

# Health check endpoint
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import httpx; resp = httpx.get('http://localhost:8000/health'); exit(0 if resp.status_code == 200 else 1)"

# Default command to run FastAPI (using the main.py entry point)
CMD ["python", "-m", "document_splitting_service.main"]
