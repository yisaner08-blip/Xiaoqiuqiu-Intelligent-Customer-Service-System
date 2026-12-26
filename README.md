# 小秋秋智能客服系统（Day04）

基于 **FastAPI + LangChain + DeepSeek + ChromaDB + Streamlit** 的智能客服演示项目。
支持 **RAG 知识库检索**（BGE 向量嵌入）、**多轮对话记忆**、**流式输出**，以及可选的**联网搜索融合问答**。

## 项目架构

```
day04/
├── app/                            # 后端
│   ├── main.py                     # FastAPI 入口（路由、统一响应、异常处理、RAG 降级）
│   ├── config/
│   │   └── config.py               # 配置类（从 .env 读取：大模型/服务器/对话/RAG）
│   ├── core/
│   │   └── conversation.py         # 多会话历史管理（按 session_id 隔离）
│   ├── prompts/
│   │   └── prompts.py              # 系统提示词（小秋秋人设）
│   ├── rag/                        # RAG 向量检索模块
│   │   ├── embeddings.py           # BGE 嵌入模型封装（SentenceTransformer，支持查询指令前缀）
│   │   ├── knowledge_base.py       # 知识库加载（txt / md / docx / pdf，按行/段落拆分）
│   │   ├── vector_store.py         # ChromaDB 向量库封装（PersistentClient + BGE 嵌入函数）
│   │   └── retriever.py            # 检索器
│   ├── services/
│   │   ├── langchain_service.py     # LangChain 对话服务（同步 + 流式）
│   │   ├── rag_service.py           # RAG 对话服务（检索知识库 + 多轮历史 + DeepSeek 生成）
│   │   ├── web_search_service.py    # Bing 联网搜索服务
│   │   └── llm/                     # LLM 适配器
│   │       ├── base.py
│   │       └── deepseek_adapter.py
│   ├── knowledge_base/              # 知识库文档目录（faq.txt / 产品手册.txt / 公司简介.txt 等）
│   ├── chroma_db/                   # Chroma 持久化数据（自动生成，勿手改）
│   ├── test_chromadb.py             # ChromaDB 最小演示（存取 + 查询）
│   ├── test_chroma_collection.py    # 集合三种操作演示（create / get / get_or_create）
│   ├── test_chroma_multi_collections.py  # 多集合隔离演示
│   ├── test_rag_full.py             # 完整 RAG 流程测试（加载知识库 → 入库 → 检索）
│   ├── demo_01_embedding.py          # 嵌入模型演示
│   ├── demo_02_search.py            # 联网搜索演示
│   └── demo_03_rag_qa.py             # RAG 问答演示
├── frontend/
│   └── test_app.py                  # Streamlit 前端（requests + SSE，带示例提问/联网开关）
├── requirements.txt
└── README.md
```

## 快速启动

### 1. 安装依赖

```powershell
.venv\Scripts\pip install -r day04\requirements.txt
```

### 2. 配置环境变量

在项目根目录 `Enterprise_Internship/` 下创建 `.env`：

```env
# 大模型
DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxx
DEEPSEEK_MODEL=deepseek-flash
BASE_URL=https://api.deepseek.com

# 服务器
HOST=127.0.0.1
PORT=8000

# 对话
MAX_HISTORY=20
DEFAULT_TEMPERATURE=0.7

# HuggingFace 国内镜像加速（解决模型下载超时）
HF_ENDPOINT=https://hf-mirror.com

# Embedding 模型（RAG 向量化）
EMBEDDING_MODEL=BAAI/bge-small-zh-v1.5
HF_HUB_DISABLE_SYMLINKS_WARNING=1
```

> `KNOWLEDGE_BASE_DIR` / `CHROMA_DB_DIR` / `RAG_TOP_K` 在 `config.py` 中已有默认值，无需配置；如需自定义再写入 `.env`。

### 3. 灌入知识库向量（首次运行或知识库变更后）

```powershell
.venv\Scripts\python.exe day04\app\test_rag_full.py
```

### 4. 启动后端（终端 1）

```powershell
.venv\Scripts\python.exe day04\app\main.py
```

启动成功后访问 http://127.0.0.1:8000/docs 可查看 Swagger 文档。
启动日志会显示当前模式：`rag`（知识库检索）/ `normal`（普通聊天，RAG 加载失败时自动降级）。

### 5. 启动前端（终端 2）

```powershell
.venv\Scripts\python.exe -m streamlit run day04\frontend\test_app.py
```

浏览器打开 http://localhost:8501。

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 服务信息 |
| GET | `/health` | 健康检查（返回当前模式 rag/normal/down） |
| POST | `/api/chat` | 同步对话（RAG 可用时返回引用来源） |
| POST | `/api/chat/stream` | 流式对话（SSE 逐块返回） |
| POST | `/api/chat/search` | 知识库 + 联网搜索 融合问答 |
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

- **RAG 知识库检索**：启动时将 `knowledge_base/` 文档批量嵌入并存入 Chroma（持久化到 `chroma_db/`）；查询时用 BGE 将问题向量化，按余弦相似度取 top_k 条注入 prompt
- **优雅降级**：RAG 服务初始化失败（缺依赖/缺文件）时自动降级为普通多轮聊天，接口不受影响
- **流式输出**：后端用 `StreamingResponse` + SSE 协议逐块推送，前端逐行解析 `data: {...}`
- **联网融合**：`/api/chat/search` 同时检索公司知识库与 Bing 搜索结果，合并上下文后由 DeepSeek 生成，并返回两类引用来源
- **会话隔离**：`ConversationManager` 按 `session_id` 维护独立历史，最多保留 `MAX_HISTORY` 轮
- **配置集中**：所有配置从 `.env` 读取，统一由 `config.py` 管理；`HF_ENDPOINT` 在导入 sentence_transformers 之前生效
- **统一异常**：所有错误返回 `{"code": 非0, "msg": "...", "data": null}` 格式