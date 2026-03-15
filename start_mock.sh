#!/bin/bash
# ShopSight - Mock模式启动脚本

echo "============================================"
echo "  ShopSight - 模拟数据模式 (Mock)"
echo "============================================"
echo ""
echo "[模式说明] Mock 模式使用模拟数据，无需配置 API Key"
echo "[适用场景] 开发调试、功能演示、快速体验"
echo ""

# 设置环境变量
export ENVIRONMENT=mock
export SEARCH_PROVIDER=mock

# 启动服务
echo "[启动] 模拟数据模式服务..."
echo ""
echo "  访问地址: http://localhost:8000"
echo "  API 文档: http://localhost:8000/docs"
echo "  按 Ctrl+C 停止"
echo ""

# 激活虚拟环境（如果存在）
if [ -f "venv/bin/activate" ]; then
    source venv/bin/activate
fi

python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
