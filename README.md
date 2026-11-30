# senti-trend

社交媒体热点话题追踪与情感分析平台 —— 《高级软件工程》项目实践

## 架构

| 服务 | 技术栈 | 端口 | 说明 |
|------|--------|------|------|
| frontend | Vue 3 + ECharts + nginx | 8080 | 看板页面（榜单/详情/预警） |
| backend | Spring Boot 3.3 (Java 17) | 8081 | 应用层，BCE 分层，REST 接口 |
| algo | Python 3.11 + FastAPI | 8000 | 分析层：分词/聚类/情感 |
| db | PostgreSQL 16 | 5432 | 八张表，见 `db/init.sql` |

## 一键启动

前置条件：已安装 Docker Desktop 并启动。

```bash
docker compose up -d --build
```

启动成功后访问：

- 看板页面：http://localhost:8080
- 后端健康检查：http://localhost:8081/api/health
- 算法服务健康检查：http://localhost:8000/health

首次启动时 `db/init.sql` 自动建表并写入种子数据，系统以**单用户演示模式**运行（页面右上角标注"演示模式"）。

## 配置（可选）

复制 `.env.example` 为 `.env` 可覆盖默认值：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| DB_PASSWORD | senti123 | 数据库密码 |
| DEMO_MODE | true | 演示模式开关 |
| LLM_API_KEY | （空） | 大模型密钥，留空则情感判定仅走规则通道 |
| LLM_BASE_URL | https://api.openai.com/v1 | 大模型接口地址 |
| LLM_MODEL | gpt-4o-mini | 大模型名称 |

密钥通过环境变量注入，不入库、不提交仓库。

## 本地开发（不用 Docker）

```bash
# 数据库仍需 Docker（或本地 PostgreSQL，执行 db/init.sql）
docker compose up -d db

# 算法服务
cd algo && pip install -r requirements.txt && uvicorn main:app --port 8000

# 后端
cd backend && mvn spring-boot:run

# 前端（开发服务器，代理到 8080；需 Node.js ≥ 18）
cd frontend && npm install && npm run dev
```

## 常用命令

```bash
docker compose logs -f backend   # 查看后端日志
docker compose down              # 停止
docker compose down -v           # 停止并清空数据（下次启动重新建表）
```
