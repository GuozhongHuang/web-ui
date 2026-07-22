# Browser Use Web UI

一个 API-first 的浏览器自动化工作台：后端使用 FastAPI，前端使用 React、TypeScript 与 Ant Design，底层继续复用 `browser-use`。

## 架构

```text
frontend/                 React + Ant Design 单页应用
src/api/app.py            FastAPI 路由与静态资源入口
src/api/schemas.py        API 数据契约与校验
src/api/services/         配置、任务生命周期与运行器
src/agent/                browser-use 扩展 Agent
src/browser/              浏览器与上下文扩展
src/controller/           MCP / 浏览器控制器
```

API 与浏览器执行引擎通过 `AgentRunner` 协议解耦，因此任务生命周期可独立测试，也便于后续替换队列或接入持久化存储。API Key 不会写入配置文件。

## 本地开发

要求 Python 3.11、Node.js 20+，推荐使用 `uv`。

```bash
uv venv --python 3.11
source .venv/bin/activate       # Windows: .venv\Scripts\activate
uv pip install -r requirements.txt
playwright install chromium

cd frontend
npm install
npm run dev
```

另开一个终端启动后端：

```bash
python webui.py --ip 127.0.0.1 --port 7788 --reload
```

开发前端地址为 `http://127.0.0.1:5173`，Vite 会把 `/api` 代理到 FastAPI。API 文档位于 `http://127.0.0.1:7788/docs`。

## 生产运行

先构建前端，再由 FastAPI 同源提供静态资源：

```bash
cd frontend
npm install
npm run build
cd ..
python webui.py --ip 0.0.0.0 --port 7788
```

也可以直接使用 Docker：

```bash
cp .env.example .env
docker compose up --build
```

工作台地址为 `http://localhost:7788`，noVNC 地址为 `http://localhost:6080/vnc.html`。

## 主要 API

- `GET /api/health`：健康检查
- `GET|PUT /api/settings`：读取或保存非敏感配置
- `GET /api/meta/providers`：模型服务商与模型列表
- `POST /api/tasks`：创建任务
- `GET /api/tasks/{id}`：获取状态、步骤与结果
- `POST /api/tasks/{id}/pause|resume|stop`：控制任务
- `POST /api/tasks/{id}/answer`：响应 Agent 的人工协助请求
- `GET /api/tasks/{id}/artifacts/{history|gif}`：下载执行产物

## 测试

```bash
uv pip install -r requirements-dev.txt
pytest tests/test_api.py
```
