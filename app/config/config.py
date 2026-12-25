# app/config.py
import os
from dotenv import load_dotenv

# 加载 .env 文件中的环境变量
load_dotenv()


class Config:
    """应用配置类 - 集中管理所有配置项"""

    # ==========================================
    # 大模型配置
    # ==========================================
    DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
    DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-flash")
    BASE_URL = os.getenv("BASE_URL", "https://api.deepseek.com")

    # ==========================================
    # 服务器配置
    # ==========================================
    HOST = os.getenv("HOST", "127.0.0.1")
    PORT = int(os.getenv("PORT", 8000))

    # ==========================================
    # 对话配置
    # ==========================================
    MAX_HISTORY = int(os.getenv("MAX_HISTORY", 50))
    DEFAULT_TEMPERATURE = float(os.getenv("DEFAULT_TEMPERATURE", 0.7))

    # ==========================================
    # 🆕 RAG 配置（新增）
    # ==========================================
    EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL")

    APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    KNOWLEDGE_BASE_DIR = os.getenv("KNOWLEDGE_BASE_DIR", os.path.join(APP_ROOT, "knowledge_base"))
    CHROMA_DB_DIR = os.getenv("CHROMA_DB_DIR", os.path.join(APP_ROOT, "chroma_db"))
    RAG_TOP_K = int(os.getenv("RAG_TOP_K", 3))


    # ==========================================
    # 验证配置
    # ==========================================
    @classmethod
    def validate(cls) -> bool:
        """验证必要的配置是否已设置"""
        if not cls.DEEPSEEK_API_KEY:
            print("⚠️ 警告：DEEPSEEK_API_KEY 未设置")
            return False
        return True


# 创建全局配置实例
config = Config()


def DEFAULT_ERROR_CODE():
    return 500