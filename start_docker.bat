@echo off
chcp 65001 >nul
title ShopSight Docker 部署

echo ============================================
echo   ShopSight - Docker 部署
echo ============================================
echo.

:: 检查 Docker
docker --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到 Docker，请安装 Docker Desktop
    pause
    exit /b 1
)

:: 检查 Docker Compose
docker compose version >nul 2>&1
if errorlevel 1 (
    docker-compose --version >nul 2>&1
    if errorlevel 1 (
        echo [错误] 未检测到 Docker Compose，请安装
        pause
        exit /b 1
    )
    set COMPOSE_CMD=docker-compose
) else (
    set COMPOSE_CMD=docker compose
)

:: 检查 .env
if not exist .env (
    echo [提示] 未找到 .env 文件
    echo [提示] 请复制 docker_env_example.txt 为 .env 并填入 API Keys
    echo.
    type docker_env_example.txt
    echo.
    echo [提示] 按任意键退出，配置好 .env 后重新运行
    pause >nul
    exit /b 0
)

echo [步骤 1/3] 构建 Docker 镜像...
%COMPOSE_CMD% build

echo.
echo [步骤 2/3] 启动所有服务...
%COMPOSE_CMD% up -d

echo.
echo [步骤 3/3] 检查服务状态...
timeout /t 10 /nobreak >nul
%COMPOSE_CMD% ps

echo.
echo ============================================
echo   部署完成！
echo ============================================
echo.
echo   访问地址: http://localhost:8000
echo   API 文档:  http://localhost:8000/docs
echo   Neo4j:    http://localhost:7474
echo   Qdrant:   http://localhost:6333/dashboard
echo.
echo ============================================
echo   常用命令:
echo ============================================
echo   查看日志:    %COMPOSE_CMD% logs -f shopsight
echo   停止服务:    %COMPOSE_CMD% down
echo   重启服务:   %COMPOSE_CMD% restart shopsight
echo   重新构建:    %COMPOSE_CMD% build --no-cache
echo.

pause
