FROM python:3.11-slim

WORKDIR /app

# Install system dependencies for asyncpg / psycopg2
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency files first for layer caching
COPY pyproject.toml ./

# Install Python dependencies — core + all provider SDKs + dev tools
# Individual providers can be installed separately: .[anthropic], .[google], .[bedrock]
RUN pip install --no-cache-dir -e ".[dev,all-providers]"

# Copy source code
COPY . .

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
