FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependency sistem minimal buat driver MySQL/MariaDB
RUN apt-get update && apt-get install -y --no-install-recommends \
    default-libmysqlclient-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install dependensi Python dulu biar layer-nya ke-cache
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Salin kode bot (cogs, database, main.py, dll.)
COPY . .

# Bikin user non-root biar gak jalan sebagai root di dalam container
RUN useradd -m -u 10001 botuser && chown -R botuser:botuser /app
USER botuser

CMD ["python", "main.py"]