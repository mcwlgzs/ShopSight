@echo off
chcp 65001 >nul
title ShopSight - 生产模式启动

echo ============================================
echo   ShopSight - 生产模式 (Production)
echo ============================================
echo.
echo [模式说明] 生产模式需要配置真实的 API Key
echo [重要提示] 请确保已在 .env 中配置以下内容：
echo   - LLM_API_KEY: 您的 API 密钥
echo   - LLM_BASE_URL: API 端点地址
echo   - LLM_MODEL: 使用的模型名称
echo.
echo [适用场景] 正式环境部署、生产环境运行
echo.

:: 检查 .env
if not exist .env (
    echo [错误] 未找到 .env 文件
    echo [解决] 请从 .env.example 创建并配置生产环境参数
    pause
    exit /b 1
)

:: 检查关键配置
findstr /C:"LLM_API_KEY=sk-mock" .env >nul
if %errorlevel%==0 (
    echo [警告] 当前使用默认 Mock API Key，请修改为真实密钥
    echo [提示] 编辑 .env 文件，设置 LLM_API_KEY 为您的真实 API Key
)

:: 设置环境变量
set ENVIRONMENT=production

:: 检查并安装依赖
if not exist venv (
    echo [步骤 1/3] 创建虚拟环境...
    python -m venv venv
)

echo [步骤 2/3] 激活虚拟环境...
call venv\Scripts\activate.bat

echo [步骤 3/3] 启动生产模式服务...
echo.
echo   访问地址: http://localhost:8000
echo   API 文档: http://localhost:8000/docs
echo   按 Ctrl+C 停止
echo.
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4

pause
