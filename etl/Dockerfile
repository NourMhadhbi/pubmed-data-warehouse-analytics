
FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY etl/requirements.txt /app/requirements.txt

RUN pip install --no-cache-dir -r requirements.txt

COPY etl/run_etl.py /app/run_etl.py

CMD ["python", "/app/run_etl.py"]
