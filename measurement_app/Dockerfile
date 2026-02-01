# measurement_app/Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Устанавливаем зависимости системы
RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Копируем и устанавливаем Python зависимости
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Копируем исходный код
COPY . .

# Делаем скрипт инициализации исполняемым
RUN chmod +x init_database.sh

# Запускаем приложение
CMD ["sh", "-c", "./init_database.sh && uvicorn app:app --host 0.0.0.0 --port 8000"]