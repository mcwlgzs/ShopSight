# Stage 1: Build frontend
FROM node:20-slim AS frontend-build
WORKDIR /frontend
# 使用国内 npm 镜像
RUN npm config set registry https://registry.npmmirror.com
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci --no-audit
COPY frontend/ .
RUN npm run build

# Stage 2: Python backend
FROM python:3.11-slim
WORKDIR /app

RUN mkdir -p /app/data

# Install uv for fast package management
RUN pip install --no-cache-dir uv

# Install curl for healthcheck
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*

# Install dependencies using uv with mirror (faster in China)
COPY requirements.txt .
RUN uv pip install --system --no-cache-dir -r requirements.txt \
    --index-url https://mirrors.aliyun.com/pypi/simple/

COPY app/ ./app/
COPY .env.example ./.env.example
COPY --from=frontend-build /static/dist ./static/dist

EXPOSE 8000

# Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/api/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
