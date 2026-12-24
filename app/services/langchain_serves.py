from typing import Iterator, List

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from day03.core.conversation import ConversationManager
from day03.prompts.prompts import SYSTEM_PROMPT


class LangChainChatService:
    def __init__(self, api_key, base_url, model, conversation_manager, temperature=0.7):
        self.conversation_manager = conversation_manager
        self.llm = ChatOpenAI(
            api_key=api_key,
            base_url=base_url,
            model=model,
            temperature=temperature,
        )
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", SYSTEM_PROMPT),
            MessagesPlaceholder("history"),
            ("human", "{question}"),
        ])
        self.parser = StrOutputParser()

    @staticmethod
    def to_lc_messages(history: List[dict]):
        """把 ConversationManager 的字典历史转成 LangChain 消息对象"""
        result = []
        for msg in history:
            if msg["role"] == "user":
                result.append(HumanMessage(content=msg["content"]))
            elif msg["role"] == "assistant":
                result.append(AIMessage(content=msg["content"]))
        return result

    def chat(self, session_id: str, message: str, temperature: float = 0.7) -> str:
        """同步对话：取历史 → 存用户消息 → 调模型 → 存助手回复 → 返回完整文本"""
        lc_history = self.to_lc_messages(
            self.conversation_manager.get_history(session_id)
        )
        self.conversation_manager.add_message(session_id, "user", message)

        chain = self.prompt | self.llm.bind(temperature=temperature) | self.parser
        reply = chain.invoke({"history": lc_history, "question": message})

        self.conversation_manager.add_message(session_id, "assistant", reply)
        return reply

    def stream_chat(self, session_id: str, message: str, temperature: float = 0.7):
        """流式对话：逐块 yield 文本片段；流结束后自动保存完整回复"""
        lc_history = self.to_lc_messages(
            self.conversation_manager.get_history(session_id)
        )
        self.conversation_manager.add_message(session_id, "user", message)

        chain = self.prompt | self.llm.bind(temperature=temperature) | self.parser
        full_reply = ""
        for chunk in chain.stream({"history": lc_history, "question": message}):
            # 推理模型在思考阶段会吐出空字符串，跳过不yield
            if not chunk:
                continue
            full_reply += chunk
            yield chunk

        self.conversation_manager.add_message(session_id, "assistant", full_reply)