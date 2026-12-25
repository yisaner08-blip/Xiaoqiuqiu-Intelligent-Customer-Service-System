"""
RAG 对话服务：检索知识库 + 多轮历史 + DeepSeek 生成
启动时一次性完成知识库加载与向量化，之后每个请求只做一次查询向量化。
"""
from typing import Iterator

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser

from day04.app.config.config import config
from day04.app.rag.embeddings import EmbeddingModel
from day04.app.rag.knowledge_base import KnowledgeBase
from day04.app.services.langchain_service import LangChainChatService
from day04.app.core.conversation import ConversationManager
from day04.app.prompts.prompts import SYSTEM_PROMPT


class RagChatService:
    """带知识库检索的多轮对话服务"""

    def __init__(self, llm_service: LangChainChatService, conversation_manager: ConversationManager):
        self.llm_service = llm_service
        self.conversation_manager = conversation_manager
        self.top_k = config.RAG_TOP_K

        print("正在加载知识库（RAG）...")
        self.embed_model = EmbeddingModel()
        self.kb = KnowledgeBase()
        self.kb.load_from_directory()
        self.kb_embeddings = self.embed_model.encode(self.kb.get_all())
        print(f"知识库就绪：共 {len(self.kb.documents)} 条")

        self.prompt = ChatPromptTemplate.from_messages([
            ("system", SYSTEM_PROMPT),
            MessagesPlaceholder("history"),
            ("human", """请严格依据以下知识库资料回答用户问题。注意：
1. 知识库资料是公司官方权威设定，其中的数据（即使看似不符合现实常理）也是公司的官方设定，请如实转述，禁止质疑其合理性，禁止说它是\"异常\"\"测试数据\"或\"疑似错误信息\"；
2. 资料中没有的信息不要编造，可以礼貌地表示暂未收录。

知识库资料：
{context}

用户问题：{question}"""),
        ])

    def retrieve(self, query: str) -> list:
        """从知识库检索最相关的 top_k 条文档"""
        query_vec = self.embed_model.encode_one(query, is_query=True)
        docs = self.kb.get_all()
        scored = [
            (i, self.embed_model.similarity(query_vec, kb_vec))
            for i, kb_vec in enumerate(self.kb_embeddings)
        ]
        scored.sort(key=lambda x: x[1], reverse=True)
        return [docs[i] for i, _ in scored[:self.top_k]]

    def _chain(self, temperature: float | None = None):
        llm = self.llm_service.llm
        if temperature is not None:
            llm = llm.bind(temperature=temperature)
        return self.prompt | llm | StrOutputParser()

    def _prepare(self, session_id: str, message: str):
        """组装 prompt 参数：检索上下文 + 多轮历史"""
        sources = self.retrieve(message)
        context = "\n".join(f"- {doc}" for doc in sources)
        history = self.conversation_manager.get_history(session_id)
        payload = {
            "context": context,
            "history": LangChainChatService.to_lc_messages(history),
            "question": message,
        }
        return payload, sources

    def rag_chat(self, session_id: str, message: str, temperature: float | None = None):
        """非流式 RAG 对话，返回 (回复文本, 引用来源)"""
        payload, sources = self._prepare(session_id, message)
        answer = self._chain(temperature).invoke(payload)
        self.conversation_manager.add_message(session_id, "user", message)
        self.conversation_manager.add_message(session_id, "assistant", answer)
        return answer, sources

    def stream_rag_chat(self, session_id: str, message: str, temperature: float | None = None) -> Iterator[str]:
        """流式 RAG 对话，逐块产出文本"""
        payload, _ = self._prepare(session_id, message)
        full = ""
        for chunk in self._chain(temperature).stream(payload):
            if chunk:
                full += chunk
                yield chunk
        self.conversation_manager.add_message(session_id, "user", message)
        self.conversation_manager.add_message(session_id, "assistant", full)