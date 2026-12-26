"""
完整RAG流程测试：加载知识库 → 存入Chroma → 检索

"""
from rag.knowledge_base import KnowledgeBase
from rag.vector_store import VectorStore

# 1. 从data目录加载知识库
print("=" * 70)
print("1. 加载知识库")
print("=" * 70)
kb = KnowledgeBase()
kb.load_from_directory()
print(f"共加载 {kb.size()} 条知识")

# 2. 存入Chroma
print("\n" + "=" * 70)
print("2. 存入Chroma向量库")
print("=" * 70)
vs = VectorStore(collection_name="knowledge")
vs.clear()                          # 清空旧数据
vs.add_documents(kb.get_all())      # 批量存入

# 3. 检索测试
print("\n" + "=" * 70)
print("3. 检索测试")
print("=" * 70)

queries = ["怎么退货？", "会员有什么优惠？", "发货多久到？", "怎么联系客服？"]

for query in queries:
    print(f"\n🔍 查询：{query}")
    results = vs.search(query, top_k=2)
    for i, r in enumerate(results, 1):
        print(f"  [{i}] (距离 {r['distance']:.3f}) {r['text'][:60]}")