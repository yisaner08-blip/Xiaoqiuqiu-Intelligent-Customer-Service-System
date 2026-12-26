import chromadb
from chromadb.utils import embedding_functions
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

from config.config import config


# 使用 config 中的 EMBEDDING_MODEL
bge_model: SentenceTransformerEmbeddingFunction = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name=config.EMBEDDING_MODEL
)

# 1. 初始化 chroma 客户端
client = chromadb.PersistentClient(path=config.CHROMA_DB_DIR)

# 2. 创建或获取集合
collection = client.create_collection(
    name="my_collection",
    embedding_function=bge_model, # 使用 BGE 模型进行嵌入
)

# 3. 插入数据
collection.add(
    documents=["这是3条文档", "这是4条文档"],
    ids=["doc3", "doc4"],
)

print(f"已添加数据到集合：{collection.count()}")

# 4. 查询数据
results = collection.query(
    query_texts="这是一条文档",
    n_results=1,
)

print(results)