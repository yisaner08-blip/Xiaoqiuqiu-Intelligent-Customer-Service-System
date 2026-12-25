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
from pydantic import BaseModel, Field

from day04.app.core.conversation import ConversationManager
from day04.app.services.langchain_service import LangChainChatService
from day04.app.services.rag_service import RagChatService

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

rag_service = None
if DEEPSEEK_API_KEY:
    try:
        llm_service = LangChainChatService(
            api_key=DEEPSEEK_API_KEY,
            base_url=DEEPSEEK_BASE_URL,
            model=DEEPSEEK_MODEL,
            conversation_manager=conversation_manager,
        )
        rag_service = RagChatService(
            llm_service=llm_service,
            conversation_manager=conversation_manager,
        )
        print("✅ RagChatService 初始化成功")
    except Exception as e:
        print(f"⚠️ RagChatService 初始化失败：{e}")
        rag_service = None
else:
    print("⚠️ 未设置 DEEPSEEK_API_KEY，请在 .env 中配置")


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
        "rag": rag_service is not None,
        "status": "running",
    })


@app.get("/health")
def health():
    return success_response(data={
        "status": "healthy",
        "rag_ready": rag_service is not None,
    })


@app.post("/api/chat")
def chat_api(request: ChatRequest):
    """
    RAG 同步对话接口。
    业务逻辑全部在 RagChatService.rag_chat 里：检索 → 生成 → 存历史。
    """
    if rag_service is None:
        return error_response(500, "RAG 服务未初始化，请检查 DEEPSEEK_API_KEY 与知识库目录")

    session_id = request.session_id or str(uuid.uuid4())

    try:
        reply, sources = rag_service.rag_chat(
            session_id=session_id,
            message=request.message,
            temperature=request.temperature,
        )
        return success_response(data={
            "reply": reply,
            "sources": sources,
            "session_id": session_id,
        })
    except Exception as e:
        return error_response(DEFAULT_ERROR_CODE(), f"RAG 对话异常: {str(e)}")


@app.post("/api/chat/stream")
def chat_stream(request: ChatRequest):
    """
    RAG 流式对话接口：SSE 逐块返回。
    结束标记中携带 sources，前端可展示引用来源。
    """
    if rag_service is None:
        raise HTTPException(status_code=DEFAULT_ERROR_CODE(), detail="RAG 服务未初始化")

    session_id = request.session_id or str(uuid.uuid4())

    def generate():
        try:
            sources = rag_service.retrieve(request.message)

            for chunk in rag_service.stream_rag_chat(
                session_id=session_id,
                message=request.message,
                temperature=request.temperature,
            ):
                payload = {"content": chunk, "done": False}
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

            done_payload = {
                "content": "[DONE]",
                "done": True,
                "session_id": session_id,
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


@app.post("/api/chat/reset")
def reset_chat(session_id: str = "default"):
    """清空指定 session 的对话历史"""
    conversation_manager.clear_session(session_id)
    return success_response(
        data={"session_id": session_id},
        msg="会话历史已重置",
    )


if __name__ == "__main__":
    if rag_service is None:
        print("⚠️ RAG 服务未就绪，请检查配置")
    else:
        print("🚀 启动：uvicorn day04.app.main:app --reload")
        uvicorn.run(app, host="127.0.0.1", port=8000)