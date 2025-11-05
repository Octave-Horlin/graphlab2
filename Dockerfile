FROM python:3.11-slim

# Install system dependencies if needed
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /work

# Copy requirements first for better caching
COPY app/requirements.txt /work/app/requirements.txt

# Install Python dependencies
RUN pip install --no-cache-dir -r /work/app/requirements.txt

# Copy application code
COPY app /work/app

# Make start script executable
RUN chmod +x /work/app/start.sh

# Expose port
EXPOSE 8000

# Default command (can be overridden in docker-compose)
CMD ["/work/app/start.sh"]

