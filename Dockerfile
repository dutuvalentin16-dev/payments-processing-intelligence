FROM python:3.11-slim-bookworm
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends openjdk-17-jdk-headless && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home appuser
COPY payments ./payments
COPY engine/src ./engine/src
USER appuser
EXPOSE 8000
CMD ["uvicorn", "payments.api:app", "--host", "0.0.0.0", "--port", "8000"]
