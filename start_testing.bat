@echo off
chcp 65001 >nul
title ShopSight - 测试模式启动

echo ============================================
echo   ShopSight - 测试模式 (Testing)
echo ============================================
echo.
echo [模式说明] 测试模式使用模拟LLM和真实搜索组件
echo [适用场景] 单元测试、集成测试、CI/CD
echo.

:: 设置环境变量
set ENVIRONMENT=testing
set SEARCH_PROVIDER=mock

:: 检查 .env
if not exist .env (
    echo [提示] 未找到 .env，从模板创建...
    copy .env.example .env >nul
)

:: 启动服务
echo [启动] 测试模式服务...
echo.
echo   访问地址: http://localhost:8000
echo   API 文档: http://localhost:8000/docs
echo   按 Ctrl+C 停止
echo.
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

pause
