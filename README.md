# 小秋秋智能客服系统（Day04）

基于 **FastAPI + LangChain + DeepSeek + Streamlit** 的智能客服演示项目。

## 项目架构

```
day04/
├── app/                        # 后端
│   ├── main.py                 # FastAPI 入口（路由、统一响应、异常处理）
│   ├── config/
│   │   └── config.py           # 配置类（从 .env 读取）
│   ├── core/
│   │   └── conversation.py    # 多会话历史管理（按 session_id 隔离）
│   ├── prompts/
│   │   └── prompts.py          # 系统提示词（小秋秋人设）
│   └── services/
│       ├── langchain_serves.py  # LangChain 对话服务（同步 + 流式）
│       └── llm/                # LLM 适配器
│           ├── base.py
│           └── deepseek_adapter.py
├── frontend/                   # Streamlit 前端
│   ├── chat_app.py             # 流式输出（httpx + SSE）
│   ├── streamlit_app.py        # 非流式输出（httpx）
│   └── test_app.py             # 流式输出（requests + 示例提问）
├── requirements.txt
└── .env                        # 环境变量（需自行创建）
```

## 快速启动

### 1. 安装依赖

```powershell
.venv\Scripts\pip install -r day04\requirements.txt
```

### 2. 配置环境变量

在项目根目录 `Enterprise_Internship/` 下创建 `.env`：

```env
DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxx
DEEPSEEK_MODEL=deepseek-chat
BASE_URL=https://api.deepseek.com
HOST=127.0.0.1
PORT=8000
MAX_HISTORY=50
DEFAULT_TEMPERATURE=0.7
```

### 3. 启动后端（终端 1）

```powershell
.venv\Scripts\python.exe day04\app\main.py
```

启动成功后访问 http://127.0.0.1:8000/docs 可查看 Swagger 文档。

### 4. 启动前端（终端 2）

```powershell
# 流式版本
.venv\Scripts\python.exe -m streamlit run day04\frontend\chat_app.py

# 非流式版本
.venv\Scripts\python.exe -m streamlit run day04\frontend\streamlit_app.py

# 测试版本（带示例提问快捷按钮）
.venv\Scripts\python.exe -m streamlit run day04\frontend\test_app.py
```

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 服务信息 |
| GET | `/health` | 健康检查 |
| POST | `/api/chat` | 同步对话（非流式） |
| POST | `/api/chat/stream` | 流式对话（SSE） |
| POST | `/api/chat/reset` | 清空指定会话历史 |

### 对话请求体

```json
{
  "message": "你好",
  "session_id": "可选，不传自动生成",
  "temperature": 0.7
}
```

### 统一响应格式

```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "reply": "回复内容",
    "session_id": "xxx"
  }
}
```

## 技术要点

- **流式输出**：后端用 `StreamingResponse` + SSE 协议逐块推送，前端逐行解析 `data: {...}`
- **会话隔离**：`ConversationManager` 按 `session_id` 维护独立历史，最多保留 `MAX_HISTORY` 轮
- **配置集中**：所有配置从 `.env` 读取，统一由 `config.py` 管理
- **统一异常**：所有错误返回 `{"code": 非0, "msg": "...", "data": null}` 格式