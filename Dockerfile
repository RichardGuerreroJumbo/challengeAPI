FROM python:3.11-slim

# Evitar archivos .pyc y buffers innecesarios
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Instalar dependencias del sistema
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Instalar requisitos globalmente (SIN el flag --user)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copiar el código
COPY . .

# Comando de inicio simple
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]