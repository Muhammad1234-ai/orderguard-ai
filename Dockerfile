FROM python:3.13-slim

# Prevent Python from writing .pyc files and buffer stdout logs
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies first to leverage Docker layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source, policy docs, web UI, and evals
COPY src/ ./src/
COPY data/ ./data/
COPY static/ ./static/
COPY evals/ ./evals/

EXPOSE 8000

CMD ["uvicorn", "src.api:app", "--host", "0.0.0.0", "--port", "8000"]