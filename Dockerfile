FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY vera_bot.py .

# Expose port
EXPOSE 5000

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD python -c "import requests; requests.get('http://localhost:5000/v1/healthz')"

# Run a single worker so in-memory challenge state stays consistent on Render.
CMD ["gunicorn", "--workers", "1", "--threads", "2", "--worker-class", "gthread", "--bind", "0.0.0.0:5000", "vera_bot:app"]
