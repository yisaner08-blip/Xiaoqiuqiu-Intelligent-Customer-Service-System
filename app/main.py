import json
import uuid
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import uvicorn
from config.config import config, DEFAULT_ERROR_CODE
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from day04.app.core.conversation import ConversationManager
from day04.app.prompts.prompts import SYSTEM_PROMPT
from day04.app.services.langchain_service import LangChainChatService
from day04.app.services.rag_service import RagChatService
from day04.app.services.web_search_service import WebSearchService

load_dotenv()

app = FastAPI(
    title="智能客服系统",
    description="Day04：RagChatService 知识库检索 + 多轮记忆 + 流式输出",
    version="4.1.0",
)

DEEPSEEK_API_KEY = config.DEEPSEEK_API_KEY
DEEPSEEK_BASE_URL = config.BASE_URL
DEEPSEEK_MODEL = config.DEEPSEEK_MODEL

conversation_manager = ConversationManager(max_history=config.MAX_HISTORY)

llm_service = None
rag_service = None
if DEEPSEEK_API_KEY:
    llm_service = LangChainChatService(
        api_key=DEEPSEEK_API_KEY,
        base_url=DEEPSEEK_BASE_URL,
        model=DEEPSEEK_MODEL,
        conversation_manager=conversation_manager,
    )
    try:
        rag_service = RagChatService(
            llm_service=llm_service,
            conversation_manager=conversation_manager,
        )
        print("✅ RagChatService 初始化成功（RAG 模式）")
    except Exception as e:
        print(f"⚠️ 知识库加载失败：{e}")
        print("↪️ 已降级为普通多轮聊天（无知识库检索）")
else:
    print("⚠️ 未设置 DEEPSEEK_API_KEY，请在 .env 中配置")


def current_mode() -> str:
    """当前服务模式：rag / normal / down"""
    if rag_service is not None:
        return "rag"
    if llm_service is not None:
        return "normal"
    return "down"

web_search = WebSearchService()

SEARCH_PROMPT = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PROMPT),
    ("human", """请根据以下【公司知识库】和【联网搜索结果】回答用户问题：
1. 公司知识库的内容是公司官方权威设定，即使看似不符合现实常理也要如实转述；
2. 联网搜索结果仅供参考，请注意时效，回答中可以注明信息来自网络；
3. 两类资料都没有的信息不要编造。

公司知识库：
{kb_context}

联网搜索结果：
{web_context}

用户问题：{question}"""),
])


class ChatRequest(BaseModel):
    """对话请求体"""
    message: str = Field(..., min_length=1, max_length=1000, description="用户消息")
    session_id: str | None = Field(None, description="会话ID，可选")
    temperature: float = Field(config.DEFAULT_TEMPERATURE, ge=0, le=2, description="温度参数")


def success_response(data=None, msg="success"):
    """统一成功响应：code=0"""
    return {"code": 0, "msg": msg, "data": data}


def error_response(code: int, msg: str, data=None):
    """统一错误响应：code 非 0"""
    return {"code": code, "msg": msg, "data": data}


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Pydantic 参数校验失败 → 400 统一结构"""
    errors = [
        {"field": ".".join(str(x) for x in e["loc"]), "msg": e["msg"]}
        for e in exc.errors()
    ]
    return JSONResponse(
        status_code=400,
        content=error_response(400, "请求参数校验失败", errors),
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """主动抛出的 HTTPException → 统一结构"""
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response(exc.status_code, str(exc.detail)),
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """未知异常 → 500 统一结构"""
    return JSONResponse(
        status_code=DEFAULT_ERROR_CODE(),
        content=error_response(DEFAULT_ERROR_CODE(), f"服务器内部错误: {str(exc)}"),
    )


@app.get("/")
def root():
    return success_response(data={
        "service": "智能客服系统",
        "version": "4.1.0",
        "mode": current_mode(),
        "status": "running",
    })


@app.get("/health")
def health():
    return success_response(data={
        "status": "healthy",
        "mode": current_mode(),
        "rag_ready": rag_service is not None,
        "web_search": True,
    })


@app.post("/api/chat")
def chat_api(request: ChatRequest):
    """
    同步对话接口。
    RAG 可用时走检索模式；知识库加载失败时自动降级为普通多轮聊天。
    """
    if llm_service is None:
        return error_response(500, "大模型服务未初始化，请检查 DEEPSEEK_API_KEY")

    session_id = request.session_id or str(uuid.uuid4())

    try:
        if rag_service is not None:
            reply, sources = rag_service.rag_chat(
                session_id=session_id,
                message=request.message,
                temperature=request.temperature,
            )
            mode = "rag"
        else:
            reply = llm_service.chat(
                session_id=session_id,
                message=request.message,
                temperature=request.temperature,
            )
            sources = []
            mode = "normal"

        return success_response(data={
            "reply": reply,
            "sources": sources,
            "mode": mode,
            "session_id": session_id,
        })
    except Exception as e:
        return error_response(DEFAULT_ERROR_CODE(), f"对话服务异常: {str(e)}")


@app.post("/api/chat/stream")
def chat_stream(request: ChatRequest):
    """
    流式对话接口：SSE 逐块返回。
    RAG 可用时返回引用来源；降级模式下 sources 为空、mode=normal。
    """
    if llm_service is None:
        raise HTTPException(status_code=DEFAULT_ERROR_CODE(), detail="大模型服务未初始化")

    session_id = request.session_id or str(uuid.uuid4())

    def generate():
        try:
            if rag_service is not None:
                sources = rag_service.retrieve(request.message)
                stream = rag_service.stream_rag_chat(
                    session_id=session_id,
                    message=request.message,
                    temperature=request.temperature,
                )
                mode = "rag"
            else:
                sources = []
                stream = llm_service.stream_chat(
                    session_id=session_id,
                    message=request.message,
                    temperature=request.temperature,
                )
                mode = "normal"

            for chunk in stream:
                payload = {"content": chunk, "done": False}
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

            done_payload = {
                "content": "[DONE]",
                "done": True,
                "session_id": session_id,
                "mode": mode,
                "sources": sources,
            }
            yield f"data: {json.dumps(done_payload, ensure_ascii=False)}\n\n"

        except Exception as e:
            err_payload = {
                "content": f"❌ 流式对话异常: {str(e)}",
                "done": True,
                "session_id": session_id,
            }
            yield f"data: {json.dumps(err_payload, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/chat/search")
def chat_with_web_search(request: ChatRequest):
    """
    知识库 + 联网搜索 融合问答接口。
    流程：检索公司知识库 → Bing 联网搜索 → 合并上下文 → 大模型生成。
    联网失败时自动退化为纯知识库回答。
    """
    if llm_service is None:
        return error_response(500, "大模型服务未初始化，请检查 DEEPSEEK_API_KEY")

    session_id = request.session_id or str(uuid.uuid4())

    try:
        kb_sources = rag_service.retrieve(request.message) if rag_service else []
        web_sources = web_search.search(request.message)

        kb_context = "\n".join(f"- {s}" for s in kb_sources) or "（知识库未检索到相关内容）"
        web_context = "\n".join(
            f"- {w['title']}：{w['snippet']}（来源：{w['url']}）" for w in web_sources
        ) or "（联网搜索无结果）"

        llm = llm_service.llm.bind(temperature=request.temperature)
        chain = SEARCH_PROMPT | llm | StrOutputParser()
        reply = chain.invoke({
            "kb_context": kb_context,
            "web_context": web_context,
            "question": request.message,
        })

        return success_response(data={
            "reply": reply,
            "kb_sources": kb_sources,
            "web_sources": web_sources,
            "session_id": session_id,
        })
    except Exception as e:
        return error_response(DEFAULT_ERROR_CODE(), f"联网问答异常: {str(e)}")


@app.post("/api/chat/reset")
def reset_chat(session_id: str = "default"):
    """清空指定 session 的对话历史"""
    conversation_manager.clear_session(session_id)
    return success_response(
        data={"session_id": session_id},
        msg="会话历史已重置",
    )


if __name__ == "__main__":
    mode = current_mode()
    if mode == "down":
        print("⚠️ 大模型服务未就绪，请检查 DEEPSEEK_API_KEY")
    else:
        print(f"🚀 当前模式：{mode}（rag=知识库检索 / normal=普通聊天）")
        print("🚀 启动：uvicorn day04.app.main:app --reload")
        uvicorn.run(app, host="127.0.0.1", port=8000)