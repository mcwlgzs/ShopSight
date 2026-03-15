# ShopSight — 多Agent电商智能分析平台

> ⚠️ **重要声明**：本项目是作者在学习多Agent系统时的**参考学习项目**，仅供学习交流使用，**严禁任何形式的商业使用**。
> 
> 本项目参考了 [MiroFish](https://github.com/666ghj/MiroFish) 的设计理念，实现了一个面向电商领域的多Agent智能分析系统。
>
> 如需商业使用，请联系原项目作者获得授权。

---

## 项目说明

本项目是作者在学习**多Agent系统**和**AI Agent框架**过程中的参考学习项目。

### 主要参考项目

#### 1. [MiroFish](https://github.com/666ghj/MiroFish) — 主要参考

**MiroFish** 是一款基于多智能体技术的 AI 预测引擎，核心创新是通过"论坛辩论"机制让多个Agent交叉验证观点。

本项目在以下方面参考了 MiroFish：

| 参考方面 | MiroFish | 本项目实现 |
|---------|----------|------------|
| **工作流设计** | 5步流程（图谱→模拟→报告→互动） | 5步流程（查询→数据收集→Agent分析→辩论→报告） |
| **前端页面风格** | JetBrains Mono + Space Grotesk + 橙色强调 | 沿用相同设计语言和配色 |
| **布局结构** | Hero + Dashboard 双栏布局 | 沿用双栏布局 |
| **视图模式** | 图谱/双栏/工作台三视图 | 沿用三视图切换 |
| **组件设计** | Step Card 卡片组件 | 参考实现卡片式步骤组件 |
| **状态指示** | 脉冲动画圆点状态 | 沿用脉冲动画状态指示 |

#### 2. [BettaFish](https://github.com/666ghj/BettaFish) — 论坛机制

BettaFish 是 MiroFish 的前身，率先提出了"论坛辩论"机制：
> Agent 不是各干各的，而是通过"论坛"交换观点。LLM 主持人识别分歧和盲区，引导下一轮深入方向。

本项目借鉴了这一机制，实现了自己的 Forum 辩论模块。

### 技术栈来源

本项目的技术栈来自于公开技术文档和开源项目：

| 技术 | 来源/参考 |
|------|----------|
| Vue 3 + Vite | 官方文档 |
| FastAPI | 官方文档 |
| Vue Router | 官方文档 |
| SSE 流式推送 | FastAPI 官方示例 |
| Neo4j 图数据库 | 官方文档 |
| Qdrant 向量库 | 官方文档 |
| ReAct Agent 模式 | [ReAct Paper](https://arxiv.org/abs/2210.03629) |

---

## 系统架构

```
用户: "分析筋膜枪市场"
         │
         ▼
    ┌─────────────────┐
    │  Vue 3 SPA      │  Home → Start → Workflow → Report → Interaction
    │  (Vite + Router) │
    └────────┬────────┘
             │ SSE / REST
             ▼
    ┌─────────────────┐
    │  FastAPI Backend │  POST /api/analyze/stream (SSE)
    │  API Layer       │  POST /api/analyze
    └────────┬────────┘
             ▼
    ┌─────────────────┐
    │  Orchestrator    │  并行调度 + 降级策略 + 任务管理
    └──┬───┬───┬──────┘
       │   │   │  asyncio.gather
       ▼   ▼   ▼
    ┌────┐┌────┐┌──────────┐
    │Trend││Review││Competitor│  三个专业 Agent
    └──┬─┘└──┬─┘└────┬─────┘
       │     │       │
       ▼     ▼       ▼
    ┌─────────────────────┐
    │    ForumEngine       │  Agent 发言 → 主持人引导 → 多轮辩论
    │  (LLM 主持人机制)    │
    └──────────┬──────────┘
               ▼
    ┌─────────────────────┐
    │    ReportEngine      │  模板 → 章节生成 → HTML 渲染
    └──────────┬──────────┘
               ▼
         分析报告 (HTML)
               │
               ▼
    ┌─────────────────────┐
    │  InteractionEngine   │  追问对话 → 知识图谱查询 → LLM 回答
    └─────────────────────┘
```

### 工作流步骤

| 步骤 | 阶段 | 说明 |
|------|------|------|
| 01 | 图谱构建 | 构建商品知识图谱，提取实体与关系 |
| 02 | 数据收集 | 多源数据采集：搜索热度、用户评论、竞品信息 |
| 03 | Agent 并行分析 | TrendAgent / ReviewAgent / CompetitorAgent 三路并行 |
| 04 | Forum 论坛辩论 | 多 Agent 论坛交叉验证，LLM 主持人引导深入 |
| 05 | 报告生成 | ReportEngine 汇总结论，生成执行摘要与策略建议 |
| 06 | 交互查看 | 支持追问对话，深入了解分析细节 |

### Agent 角色

| Agent | 职责 | 分析维度 |
|-------|------|---------|
| **TrendAgent** | 市场趋势分析 | 搜索热度、价格带、季节性、新兴趋势 |
| **ReviewAgent** | 用户评论分析 | 情感分布、好评要素、差评痛点、未满足需求 |
| **CompetitorAgent** | 竞品格局分析 | 市场集中度、头部玩家、定价策略、渠道分布 |

### Forum 协作机制

借鉴 [BettaFish](https://github.com/666ghj/BettaFish) 的创新设计：Agent 不是各干各的，而是通过"论坛"交换观点。LLM 主持人识别分歧和盲区，引导下一轮深入方向，避免单一视角的局限。

---

## 快速开始

### 方式一：前后端分离开发（推荐）

> 说明：当前 RAG 底座默认为 **Qdrant（向量库）+ Neo4j（图谱）**。推荐使用 Docker 启动这两个依赖服务。

#### 1) 启动依赖服务（Qdrant + Neo4j + Redis）

```bash
docker compose up -d qdrant neo4j redis
```

依赖服务地址：
- Qdrant: `http://localhost:6333`
- Neo4j Browser: `http://localhost:7474`（默认账号 `neo4j` / 密码 `shopsight`）
- Redis: `localhost:6379`

#### 2) 启动后端（FastAPI）

```bash
# 安装后端依赖
pip install -r requirements.txt

# 启动后端（Demo 模式，无需 API Key）
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

后端启动后可验证：
- `GET http://localhost:8000/api/health`
- `GET http://localhost:8000/api/rag/status`（查看 qdrant/neo4j 可用性）

#### 3) 启动前端（Vite）

```bash
cd frontend
npm install
npm run dev
```

打开浏览器访问 `http://localhost:5173/` 即可使用完整功能。

#### Windows / PowerShell（推荐命令）

```powershell
Copy-Item .env.example .env

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 方式二：生产部署

```bash
# 构建前端
cd frontend && npm install && npm run build && cd ..

# 启动后端（自动 serve 前端 dist）
python -m app.main
```

访问 `http://localhost:8000/` 即可。

### 方式三：Docker 一键启动

```bash
docker compose up --build
```

### 方式四：Docker 开发模式（热重载）

```bash
docker compose -f docker-compose.yml -f docker-compose.override.yml up --build
```

### 方式五：接入真实 LLM

```bash
cp .env.example .env
# 编辑 .env：DEMO_MODE=false, LLM_API_KEY=sk-xxx
python -m app.main
```

---

## 常见问题排查（本地启动）

### 1) PowerShell 提示找不到 docker 命令

- **现象**：`docker : 无法将“docker”项识别为 cmdlet...`
- **原因**：未安装 Docker Desktop，或 docker 未加入 PATH
- **处理**：
  - 安装 Docker Desktop for Windows
  - 启动 Docker Desktop 后，**重开** PowerShell 再试 `docker version`

### 2) Qdrant / Neo4j 启动了但后端仍显示不可用

- 先确认服务是否在本机端口监听：
  - Qdrant: 打开 `http://localhost:6333`
  - Neo4j: 打开 `http://localhost:7474`
- 再检查 `.env`（或 docker compose 的 environment）是否一致：
  - `QDRANT_URL=http://localhost:6333`
  - `NEO4J_URI=bolt://localhost:7687`
  - `NEO4J_USERNAME=neo4j`
  - `NEO4J_PASSWORD=shopsight`

### 3) 端口被占用（8000/5173/6333/7474/7687）

- **现象**：启动时报 `Address already in use`
- **处理**：改端口或关闭占用进程；Docker 方式可以在 `docker-compose.yml` 修改映射端口。

### 4) 首次启动很慢（embedding 模型下载）

- **原因**：`sentence-transformers` 首次会下载本地 embedding 模型（默认 `paraphrase-multilingual-MiniLM-L12-v2`）
- **建议**：
  - 先耐心等首次下载完成（后续会缓存）
  - 如需更换模型，修改 `.env`：`EMBEDDING_LOCAL_MODEL=...`

### 5) 不想启动 Qdrant/Neo4j 也要跑通（仅开发兜底）

在 `.env` 设置：

```bash
RAG_BACKEND=in-memory-fallback
```

该模式用于快速开发/测试，不具备持久化与标准向量检索能力。

---

## 项目结构

```
├── frontend/                    # Vue 3 前端 SPA
│   ├── index.html               # HTML 入口
│   ├── vite.config.js           # Vite 配置 + API 代理
│   ├── package.json
│   └── src/
│       ├── main.js              # Vue 应用入口
│       ├── App.vue              # 根组件 + 全局样式
│       ├── router/index.js      # Vue Router 路由配置
│       ├── api/index.js         # Axios + SSE 封装
│       ├── views/
│       │   ├── Home.vue          # 首页：Hero + Dashboard + 开始入口
│       │   ├── StartView.vue     # 开始页：工作流说明 + 输入控制台
│       │   ├── WorkflowView.vue  # 工作流页面：分步分析
│       │   ├── AnalysisView.vue  # 分析页：Agent 卡片 + 日志
│       │   ├── ReportView.vue    # 报告页：报告展示 + 元信息
│       │   ├── InteractionView.vue # 交互页：追问对话
│       │   └── SettingsView.vue  # 设置页：配置管理
│       └── components/
│           ├── Navbar.vue        # 顶部导航栏
│           ├── AgentCard.vue     # Agent 状态卡片
│           ├── WorkflowSteps.vue # 工作流步骤可视化
│           ├── SystemLogs.vue    # 系统日志面板
│           ├── HistoryList.vue   # 历史记录卡片列表
│           ├── ChatPanel.vue     # AI 对话面板
│           ├── KnowledgeGraph.vue # 知识图谱可视化
│           ├── AgentTimeline.vue # Agent 执行时间线
│           ├── DashboardStats.vue # 仪表盘统计
│           ├── ViewModeSwitch.vue # 视图模式切换
│           ├── Toast.vue         # 通知提示
│           └── workflow/         # 工作流步骤组件
│               ├── StepDataCollection.vue  # 数据收集
│               ├── StepGraphBuild.vue      # 图谱构建
│               ├── StepAnalysis.vue        # 分析执行
│               ├── StepInteraction.vue     # 交互对话
│               └── StepReport.vue          # 报告生成
│
├── app/                         # FastAPI 后端
│   ├── main.py                  # 应用入口 + SPA 服务
│   ├── config.py                # Pydantic Settings 配置
│   ├── config_multi.py          # 多环境配置
│   ├── container.py             # 依赖注入容器
│   ├── exceptions.py            # 自定义异常
│   ├── metrics.py               # Prometheus 指标
│   ├── api/                     # API 路由 + 数据模型
│   │   ├── routes.py            # API 路由定义
│   │   └── schemas.py           # Pydantic 数据模型
│   ├── core/                    # 核心调度
│   │   ├── orchestrator.py       # 任务调度器（并行 + 降级）
│   │   ├── task_manager.py      # 任务管理器
│   │   ├── task_concurrent.py   # 并发任务处理
│   │   ├── tasks.py            # 任务定义
│   │   ├── cache.py             # 缓存管理
│   │   ├── cache_rag.py        # RAG 缓存
│   │   ├── retry.py             # 重试机制
│   │   ├── recommendation.py    # 推荐系统
│   │   ├── limits.py            # 限流管理
│   │   └── summarizer.py        # 摘要生成
│   ├── agents/                  # Agent 系统
│   │   ├── base.py              # Agent 基类
│   │   ├── react_base.py        # ReAct 基础 Agent
│   │   ├── factory.py           # Agent 工厂
│   │   ├── trend_agent.py       # 市场趋势分析 Agent
│   │   ├── review_agent.py      # 用户评论分析 Agent
│   │   ├── competitor_agent.py   # 竞品分析 Agent
│   │   └── reflection.py         # 反思机制
│   ├── forum/                   # 论坛协作引擎
│   │   ├── engine.py            # 论坛引擎
│   │   └── host.py              # LLM 主持人
│   ├── report/                  # 报告生成引擎
│   │   ├── engine.py            # 报告引擎
│   │   ├── agent.py             # 报告 Agent
│   │   ├── agent_enhanced.py    # 增强报告 Agent
│   │   ├── renderer.py          # HTML 渲染器
│   │   ├── charts.py            # 图表生成
│   │   ├── insight.py           # 洞察提取
│   │   └── tools.py            # 报告工具集
│   ├── tools/                   # Agent 工具集
│   │   ├── base.py              # 工具基类
│   │   ├── web_search.py        # 网页搜索
│   │   ├── tavily_search.py     # Tavily 搜索
│   │   ├── review_search.py     # 评论搜索
│   │   ├── market_search.py     # 市场搜索
│   │   ├── rag_search.py        # RAG 检索
│   │   ├── keyword_optimizer.py  # 关键词优化
│   │   ├── forum_reader.py      # 论坛读取
│   │   └── selector.py          # 选择器
│   ├── llm/                     # LLM 客户端
│   │   ├── client.py            # OpenAI 客户端
│   │   ├── client_cached.py     # 带缓存的客户端
│   │   └── mock.py              # Mock LLM
│   ├── rag/                     # 向量检索
│   │   ├── store.py             # 向量存储
│   │   ├── retriever.py         # 检索器
│   │   ├── retriever_enhanced.py # 增强检索器
│   │   ├── embeddings.py        # Embedding 服务
│   │   ├── chunker.py           # 文本分块
│   │   └── cleaner.py           # 数据清洗
│   ├── graph/                   # 图谱系统
│   │   ├── neo4j_store.py       # Neo4j 存储
│   │   ├── entities.py          # 图谱实体
│   │   ├── reasoner.py          # 图谱推理
│   │   └── __init__.py
│   ├── ports/                   # 端口抽象层
│   │   ├── vector_search.py     # 向量搜索接口
│   │   ├── graph_store.py       # 图谱存储接口
│   │   └── embedding.py        # Embedding 接口
│   ├── adapters/                # 适配器实现
│   │   ├── vector_qdrant.py     # Qdrant 适配器
│   │   ├── vector_inmemory.py   # 内存向量适配器
│   │   ├── embedding_bge_m3.py  # BGE-M3 Embedding
│   │   ├── embedding_sbert.py   # SBERT Embedding
│   │   ├── graph_neo4j.py       # Neo4j 图谱适配器
│   │   ├── reranker.py          # 重排序器
│   │   └── graph_null.py        # 空图谱适配器
│   ├── db/                      # 数据库层
│   │   ├── engine.py            # 数据库引擎
│   │   ├── models.py            # 数据模型
│   │   └── repo.py              # 数据仓库
│   ├── state/                   # 状态模型
│   └── utils/                   # 工具函数
│       ├── logger.py            # 日志工具
│       ├── agent_logger.py      # Agent 日志
│       └── text_processing.py   # 文本处理
│
├── tests/                       # pytest 测试
├── static/dist/                 # 前端构建产物（生产模式）
├── Dockerfile
├── docker-compose.yml
├── docker-compose.override.yml
├── requirements.txt
├── .env.example
└── README.md
```

---

## API 文档

启动后访问以下地址：

| 地址 | 说明 |
|------|------|
| `/api/docs` | Swagger UI (推荐) |
| `/api/redoc` | ReDoc |
| `/api/openapi.json` | OpenAPI JSON |
| `/metrics` | Prometheus 指标 |

---

## 搜索提供商

| 提供商 | 环境变量 | 说明 |
|--------|----------|------|
| mock | 默认 | 内置模拟数据，无需配置 |
| serpapi | `SERPAPI_KEY` | SerpAPI Google 搜索 |
| tavily | `TAVILY_API_KEY` | Tavily AI 搜索 |
| bing | `BING_API_KEY` | Bing Web Search |
| baidu | `BAIDU_API_KEY`, `BAIDU_SECRET_KEY` | 百度搜索 |
| google | `GOOGLE_API_KEY`, `GOOGLE_CSE_ID` | Google Custom Search |

---

## API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 健康检查，返回运行模式 |
| GET | `/api/system/healthz` | 系统健康检查 |
| GET | `/api/rag/status` | 查看 RAG 服务状态 |
| GET | `/api/system/stats` | 系统统计信息 |
| GET | `/api/history` | 获取分析历史记录 |
| GET | `/api/recommendations` | 获取推荐分析 |
| GET | `/api/tasks` | 获取所有任务列表 |
| GET | `/api/tasks/{task_id}` | 获取指定任务详情 |
| GET | `/api/tasks/{task_id}/progress` | 获取任务进度 |
| GET | `/api/tasks/{task_id}/logs` | 获取任务日志 |
| GET | `/api/tasks/{task_id}/agent-log` | 获取 Agent 执行日志 |
| GET | `/api/report/{task_id}/sections` | 获取报告章节 |
| GET | `/api/report/{task_id}/download` | 下载报告文件 |
| GET | `/api/report/tools` | 获取报告可用工具 |
| GET | `/api/export/{task_id}` | 导出分析结果 |
| GET | `/api/search/suggestions` | 搜索建议 |
| GET | `/api/settings` | 获取系统设置 |
| POST | `/api/analyze` | 同步分析，返回完整报告 |
| POST | `/api/analyze/stream` | SSE 流式分析，实时推送进度 |
| POST | `/api/analyze/bulk` | 批量分析多个关键词 |
| POST | `/api/report/chat` | 报告对话交互 |
| POST | `/api/query/expand` | 扩展用户查询 |
| POST | `/api/settings` | 更新系统设置 |
| POST | `/api/feedback` | 提交反馈 |
| DELETE | `/api/tasks/{task_id}` | 删除任务 |

---

## 技术栈

### 前端
- **Vue 3** — Composition API + `<script setup>`
- **Vue Router 4** — 前端路由，Home / Start / Workflow / Analysis / Report / Interaction / Settings 多页面
- **Vite 6** — 开发服务器 + 构建工具 + API 代理
- **Axios** — HTTP 客户端
- **SSE (Server-Sent Events)** — 实时流式推送
- **ECharts** — 知识图谱可视化
- **JetBrains Mono / Inter / Noto Sans SC** — 专业字体

### 后端
- **FastAPI** — 异步 Python Web 框架
- **AsyncOpenAI** — 异步 LLM 调用 + 流式 + 重试
- **SSE (sse-starlette)** — Server-Sent Events 实时推送
- **Pydantic Settings** — 类型安全配置管理
- **SQLAlchemy Async** — 异步 ORM
- **Prometheus** — 指标监控
- **Qdrant** — 向量数据库
- **Neo4j** — 图数据库
- **ReAct** — Agent 推理框架
- **BGE-M3 / SBERT** — 多语言 Embedding

---

## 部署指南

### Docker Compose (推荐)

```bash
# 克隆后直接启动
docker compose up -d

# 查看日志
docker compose logs -f shopsight

# 停止
docker compose down
```

### 生产环境注意事项

1. **修改默认密码**：编辑 `.env` 文件，修改以下配置：
   ```
   NEO4J_PASSWORD=your-secure-password
   LLM_API_KEY=your-llm-key
   ```

2. **配置域名**：反向代理 Nginx 配置示例：
   ```nginx
   server {
       listen 80;
       server_name your-domain.com;
       location / {
           proxy_pass http://localhost:8000;
           proxy_set_header Host $host;
           proxy_set_header X-Real-IP $remote_addr;
       }
   }
   ```

3. **监控**：Prometheus 抓取配置：
   ```yaml
   scrape_configs:
     - job_name: 'shopsight'
       static_configs:
         - targets: ['your-domain.com:8000']
   ```

4. **资源限制**：Docker Compose 已内置 CPU/内存限制

---

## 技术亮点

- **前后端分离架构**：Vue 3 SPA + FastAPI REST，开发与部署灵活
- **多 Agent 并行 + Forum 辩论**：不是简单分工，而是有主持人引导的交叉验证机制
- **异步全链路**：FastAPI + asyncio.gather + AsyncOpenAI，真正并行
- **SSE 实时推送**：分析进度实时可视化，每个 Agent 状态独立更新
- **优雅降级**：单个 Agent 失败不崩溃，用已有结果继续生成报告
- **零配置 Demo**：内置 MockLLM，无需 API Key 即可演示完整流程
- **一行 Docker 部署**：前端构建 + 后端 serve 一体化
- **结构化日志**：全链路 task_id 追踪
- **知识图谱增强**：Neo4j 图谱 + 实体关系推理，提升分析深度
- **交互式追问**：报告生成后仍可追问，基于知识图谱进行多轮对话
- **ReAct Agent 框架**：Reasoning + Acting 模式，复杂任务拆解执行
- **多源数据采集**：整合搜索、评论、竞品等多维度数据
- **智能查询扩展**：自动扩展用户Query，提升检索效果
- **批量分析**：支持同时分析多个商品/品类
- **灵活嵌入层**：支持 BGE-M3、SBERT 等多种 Embedding 模型
- **缓存加速**：RAG 结果缓存 + LLM 响应缓存，加速重复查询

---

## License

**版权所有 © 2024 ShopSight 作者保留所有权利**

本项目为**学习参考项目**，仅供个人学习研究使用，**严禁以下行为**：

- ❌ 任何形式的商业使用
- ❌ 用于任何商业产品或服务
- ❌ 二次开发后作为商业产品发布
- ❌ 未授权的复制、传播、分发

如需商业授权使用，请联系原项目作者。

---

**参考项目 License**：
- [MiroFish](https://github.com/666ghj/MiroFish) - MIT License
- [BettaFish](https://github.com/666ghj/BettaFish) - MIT License
