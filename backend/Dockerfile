FROM python:3.11-slim

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制后端代码
COPY . .

# 创建数据目录
RUN mkdir -p /data /frontend

ENV DB_PATH=/data/filament.db
ENV FRONTEND_PATH=/frontend

EXPOSE 8000

CMD ["python", "main.py"]
