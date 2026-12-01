FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATABASE_PATH=/app/data/inventory.db

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py models.py ./
COPY templates ./templates
COPY static ./static

RUN mkdir -p /app/data
EXPOSE 5000

CMD ["python", "app.py"]
