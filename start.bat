@echo off
chcp 65001 >nul
title ShopSight 本地启动

echo ============================================
echo   ShopSight - 多Agent电商智能分析平台
echo ============================================
echo.

:: 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到 Python，请安装 Python 3.10+
    pause
    exit /b 1
)

:: 检查 .env
if not exist .env (
    echo [提示] 未找到 .env，从模板创建...
    copy .env.example .env >nul
    echo [提示] 已创建 .env，默认为 DEMO 模式（无需 API Key）
    echo [提示] 如需使用真实 LLM，请编辑 .env 配置
    echo.
)

:: 检查虚拟环境
if not exist venv (
    echo [步骤 1/4] 创建虚拟环境...
    python -m venv venv
)

:: 激活虚拟环境
echo [步骤 2/4] 激活虚拟环境...
call venv\Scripts\activate.bat

:: 安装依赖
echo [步骤 3/4] 安装 Python 依赖（国内镜像加速）...
pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/ --quiet

:: 检查前端构建
if not exist static\dist\index.html (
    echo [提示] 未找到前端构建产物，尝试构建...
    where npm >nul 2>&1
    if not errorlevel 1 (
        pushd frontend
        call npm install
        call npm run build
        popd
    ) else (
        echo [警告] 未安装 Node.js，跳过前端构建。将以纯 API 模式运行。
    )
)

:: 启动后端
echo [步骤 4/4] 启动 ShopSight 服务...
echo.
echo   访问地址: http://localhost:8000
echo   API 文档: http://localhost:8000/docs
echo   按 Ctrl+C 停止
echo.
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

pause
