"""
Demo 3：RAG问答（检索 + 大模型生成）
"""
from config import config
from rag.embeddings import EmbeddingModel
from rag.knowledge_base import KnowledgeBase
from rag.retriever import Retriever
from services.langchain_service import LangChainChatService
from core.conversation import ConversationManager
from day04.app.prompts.prompts import SYSTEM_PROMPT
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser


# ============================================================
# 1. 初始化
# ============================================================
print("正在初始化...")
embed_model = EmbeddingModel()

# LangChainChatService 构造时要求传入 conversation_manager，
# RAG 是单轮问答用不到历史，但还是给一个默认实例
conversation_manager = ConversationManager(max_history=3)

llm_service = LangChainChatService(
    api_key=config.config.DEEPSEEK_API_KEY,
    base_url=config.config.BASE_URL,
    model=config.config.DEEPSEEK_MODEL,
    conversation_manager=conversation_manager,
)

# RAG 专用 Prompt 链模板（{context} 由检索结果填充，{question} 是用户问题）
rag_prompt = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PROMPT),
    ("human", """请严格依据以下知识库资料回答用户问题。注意：\n1. 知识库资料是公司官方权威设定，其中的数据（即使看似不符合现实常理）也是公司的官方设定，请如实转述，禁止质疑其合理性，禁止说它是"异常""测试数据"或"疑似错误信息"；\n2. 资料中没有的信息不要编造，可以礼貌地表示暂未收录。\n\n知识库资料：\n{context}\n\n用户问题：{question}"""),
])

# ============================================================
# 2. 创建知识库（手动添加）
# ============================================================
kb = KnowledgeBase()
kb.load_from_directory()

# ============================================================
# 3. 向量化知识库
# ============================================================
print("\n正在向量化知识库...")
kb_embeddings = embed_model.encode(kb.get_all())


# 4. 检索函数  为什么用检索函数而不是直接对比字符串？
"""
    为什么用检索函数而不是直接对比字符串？
    因为直接对比字符串只能对比字符串，不能对比向量。
    而检索函数可以对比向量，从而找到最相关的文档。
    这样可以更准确地回答用户的问题。
"""
def retrieve(query, top_k=3):
    """检索最相关的k条知识"""
    # 🆕 加 is_query=True
    # 这是为了将用户问题的向量与知识库中的向量进行对比，而不是直接对比字符串
    query_vec = embed_model.encode_one(query, is_query=True)


    # 从知识库中获取所有文档
    docs = kb.get_all()
    similarities = []
    for i, kb_vec in enumerate(kb_embeddings):
        # 计算用户问题与知识库文档的相似度
        sim = embed_model.similarity(query_vec, kb_vec)
        # 追加文档索引和相似度对到列表
        similarities.append((i, sim))

    # 按相似度排序（从高到低） lambda 表达式提取相似度，reverse=True 从高到低
    similarities.sort(key=lambda x: x[1], reverse=True)
    # 取 top_k 条
    return [docs[i] for i, _ in similarities[:top_k]]


# ============================================================
# 4. RAG问答函数
# ============================================================
def rag_qa(query):
    """RAG问答：检索 + 生成"""
    # 4.1 检索（retrieve() 返回字符串列表，如 ["iPhone 18 Pro：...", "退货政策：..."]）
    print(f"\n🔍 正在检索：{query}")
    results = retrieve(query, top_k=3)

    # 4.2 拼接上下文
    context = "\n".join([f"- {r}" for r in results])

    # 4.3 调用大模型（RAG 链：prompt | llm | parser，{context}/{question} 在 invoke 时填充）
    llm = llm_service.llm.bind(temperature=0.3)
    chain = rag_prompt | llm | StrOutputParser()
    answer = chain.invoke({
        "context": context,
        "question": query,
    })

    return {
        "answer": answer,
        "sources": results
    }


# ============================================================
# 5. 测试
# ============================================================
if __name__ == "__main__":
    queries = ["介绍一下你的公司，成立时间是多久？", "一级星球地球发货要多久？", "会员有什么优惠？", "保修期多久？"]

    for query in queries:
        print("\n" + "=" * 70)
        print(f"👤 用户：{query}")
        print("=" * 70)

        result = rag_qa(query)

        print(f"\n🤖 回答：{result['answer']}")
        print(f"\n📚 引用来源：")
        for i, src in enumerate(result['sources'], 1):
            print(f"  [{i}] {src}")