# Dockerfile
FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/workspace

# Set work directory
WORKDIR /workspace

# Install system dependencies (netcat is useful for checking PG availability in entrypoint)
RUN apt-get update && apt-get install -y --no-install-recommends \
    netcat-openbsd \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install python requirements
COPY requirements.txt /workspace/
RUN pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . /workspace/

# Give executable rights to startup script
RUN chmod +x /workspace/entrypoint.sh

# Expose API port
EXPOSE 8000

# Execute entrypoint
ENTRYPOINT ["/workspace/entrypoint.sh"]
