#!/bin/bash
# ShopSight - 测试模式启动脚本

echo "============================================"
echo "  ShopSight - 测试模式 (Testing)"
echo "============================================"
echo ""
echo "[模式说明] 测试模式使用模拟LLM和真实搜索组件"
echo "[适用场景] 单元测试、集成测试、CI/CD"
echo ""

# 设置环境变量
export ENVIRONMENT=testing
export SEARCH_PROVIDER=mock

# 检查 .env
if [ ! -f .env ]; then
    echo "[提示] 未找到 .env，从模板创建..."
    cp .env.example .env
fi

# 启动服务
echo "[启动] 测试模式服务..."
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
