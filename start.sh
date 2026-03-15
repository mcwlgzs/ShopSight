#!/usr/bin/env bash
set -e

echo "============================================"
echo "  ShopSight - 多Agent电商智能分析平台"
echo "============================================"
echo

# 检查 Python
if ! command -v python3 &>/dev/null; then
    echo "[错误] 未检测到 python3，请安装 Python 3.10+"
    exit 1
fi

# 检查 .env
if [ ! -f .env ]; then
    echo "[提示] 未找到 .env，从模板创建..."
    cp .env.example .env
    echo "[提示] 已创建 .env，默认为 DEMO 模式"
    echo
fi

# 虚拟环境
if [ ! -d venv ]; then
    echo "[步骤 1/4] 创建虚拟环境..."
    python3 -m venv venv
fi

echo "[步骤 2/4] 激活虚拟环境..."
source venv/bin/activate

echo "[步骤 3/4] 安装 Python 依赖..."
pip install -r requirements.txt --quiet

# 前端构建
if [ ! -f static/dist/index.html ]; then
    echo "[提示] 未找到前端构建产物，尝试构建..."
    if command -v npm &>/dev/null; then
        (cd frontend && npm install && npm run build)
    else
        echo "[警告] 未安装 Node.js，跳过前端构建。"
    fi
fi

echo "[步骤 4/4] 启动 ShopSight 服务..."
echo
echo "  访问地址: http://localhost:8000"
echo "  API 文档: http://localhost:8000/docs"
echo "  按 Ctrl+C 停止"
echo
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
