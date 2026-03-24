FROM python:3.11-slim

WORKDIR /app

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ .

RUN mkdir -p /data /frontend

COPY frontend/ /frontend/

ENV DB_PATH=/data/filament.db
ENV FRONTEND_PATH=/frontend

EXPOSE 8000

CMD ["python", "main.py"]
