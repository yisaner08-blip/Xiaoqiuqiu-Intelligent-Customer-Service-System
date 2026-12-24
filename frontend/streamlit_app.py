"""
小秋秋智能客服 - Streamlit 前端（非流式版本）
与 chat_app.py 结构一致，区别在于调用 /api/chat 一次性返回完整回复
"""
import uuid

import streamlit as st
import httpx

# ========== 页面配置（必须是第一个 st 命令，只能调用一次） ==========
st.set_page_config(
    page_title="小秋秋智能客服（非流式）",
    page_icon="🛎️",
    layout="wide"
)

API_BASE = "http://127.0.0.1:8000"

# ========== GTA6 Vice City × 西部荒野 风格主题 ==========
st.markdown(
    """
    <style>
    /* ---- 主背景：Vice City 夜色霓虹图 + 暗色遮罩（挂在 body 最外层） ---- */
    body {
        background:
            linear-gradient(rgba(10,10,15,0.55), rgba(10,10,15,0.65)),
            url("https://images.unsplash.com/photo-1519501025264-65ba15a82390?q=80&w=1920&auto=format&fit=crop");
        background-size: cover;
        background-position: center;
        background-repeat: no-repeat;
        background-attachment: fixed;
    }
    /* 主内容容器全部透明，让 body 背景图透出 */
    .stApp,
    .stApp > div,
    section.main,
    [data-testid="stAppViewContainer"],
    [data-testid="stHeader"] {
        background: transparent !important;
    }

    /* ---- 侧边栏：深棕黑，西部荒野质感 ---- */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #1a1208 0%, #0f0a05 100%);
        border-right: 2px solid #c9a227;
    }
    [data-testid="stSidebar"] * {
        font-family: "Georgia", "Times New Roman", serif;
    }

    /* ---- 标题：霓虹渐变 + 西部粗衬线 ---- */
    h1 {
        font-family: "Georgia", "Impact", serif;
        font-weight: 900;
        letter-spacing: 0.05em;
        text-transform: uppercase;
        background: linear-gradient(90deg, #ff2d78 0%, #ff6b35 40%, #ffd700 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-shadow: none !important;
        border-bottom: 2px solid #c9a227;
        padding-bottom: 0.4rem;
    }

    /* ---- caption 副标题：暖金小字 ---- */
    .stCaption {
        color: #c9a227 !important;
        font-family: "Georgia", serif;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        font-size: 0.75rem !important;
    }

    /* ---- 聊天气泡 ---- */
    [data-testid="stChatMessage"] {
        background: transparent;
        padding: 0;
        margin-bottom: 0.8rem;
    }
    [data-testid="stChatMessage"] [data-testid="stChatMessageContent"] {
        border-radius: 4px;
        padding: 0.9rem 1.2rem;
        line-height: 1.7;
        font-family: "Georgia", "Times New Roman", serif;
        box-shadow: 2px 2px 8px rgba(0,0,0,0.6);
    }

    /* 用户消息：粉霓虹底，Vice City 招牌色 */
    div[data-testid="stChatMessage"]:has(div[aria-label*="user"])
    [data-testid="stChatMessageContent"],
    div[data-testid="stChatMessage"]:has(div[aria-label*="user"])
    [data-testid="stChatMessageContent"] * {
        background: linear-gradient(135deg, #ff2d78, #c4156f) !important;
        color: #fff0f5 !important;
        border-left: 4px solid #ffd700;
    }

    /* 助手消息：深棕牛皮纸底，西部风 */
    div[data-testid="stChatMessage"]:has(div[aria-label*="assistant"])
    [data-testid="stChatMessageContent"] {
        background: #2a1f0e !important;
        color: #e8d5a3 !important;
        border-left: 4px solid #c9a227;
    }

    /* ---- 输入框：霓虹边框 ---- */
    [data-testid="stChatInput"] {
        border-radius: 4px;
        border: 2px solid #ff2d78 !important;
        overflow: hidden;
    }
    [data-testid="stChatInput"] textarea {
        color: #e8d5a3 !important;
        background: #1a1208 !important;
        font-family: "Georgia", serif;
    }
    [data-testid="stChatInputContainer"] {
        background: #0a0a0f;
        border-top: 2px solid #c9a227;
        padding-top: 0.8rem;
    }

    /* ---- 按钮：西部徽章风 ---- */
    .stButton > button {
        border-radius: 2px;
        border: 1px solid #c9a227;
        background: #1a1208;
        color: #c9a227;
        font-family: "Georgia", serif;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.1em;
        transition: all 0.2s ease;
    }
    .stButton > button:hover {
        background: #c9a227;
        color: #1a1208;
        box-shadow: 0 0 16px rgba(201,162,39,0.4);
    }
    /* 主按钮（登录）粉霓虹 */
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #ff2d78, #c4156f);
        color: #fff0f5;
        border: none;
    }
    .stButton > button[kind="primary"]:hover {
        background: #ff2d78;
        box-shadow: 0 0 20px rgba(255,45,120,0.6);
    }

    /* ---- 侧边栏标题 ---- */
    [data-testid="stSidebar"] h2 {
        color: #ffd700 !important;
        font-family: "Georgia", serif;
        text-transform: uppercase;
        letter-spacing: 0.1em;
        border-bottom: 1px solid #c9a227;
        padding-bottom: 0.3rem;
    }

    /* ---- info / success / warning ---- */
    .stAlert {
        border-radius: 2px;
        border-left: 4px solid #c9a227;
        background: #1a1208;
        color: #e8d5a3;
        font-family: "Georgia", serif;
    }

    /* ---- 输入框 label / text_input ---- */
    [data-testid="stTextInput"] input {
        background: #0f0a05 !important;
        color: #e8d5a3 !important;
        border: 1px solid #c9a227 !important;
        font-family: "Georgia", serif;
    }
    [data-testid="stTextInput"] label {
        color: #ffd700 !important;
        font-family: "Georgia", serif;
    }

    /* ---- spinner 颜色 ---- */
    .stSpinner > div {
        border-top-color: #ff2d78 !important;
    }

    /* ---- 隐藏默认页脚 ---- */
    footer {visibility: hidden;}
    #MainMenu {visibility: hidden;}
    </style>
    """,
    unsafe_allow_html=True,
)

# ========== 初始化 session_state（刷新后自动恢复的状态） ==========
if "username" not in st.session_state:
    st.session_state.username = ""
if "sessions" not in st.session_state:
    st.session_state.sessions = []
if "current_session_id" not in st.session_state:
    st.session_state.current_session_id = None
if "messages" not in st.session_state:
    st.session_state.messages = {}

def create_new_session():
    """新建一个会话并切换过去"""
    new_id = str(uuid.uuid4())
    st.session_state.sessions.insert(0, {"session_id": new_id, "title": "新会话"})
    st.session_state.messages[new_id] = []
    st.session_state.current_session_id = new_id

# ========== 左侧栏 ==========
with st.sidebar:
    st.header("👤 登录")

    if not st.session_state.username:
        name = st.text_input("你的名字")
        if st.button("登 录", type="primary", use_container_width=True):
            if name.strip():
                st.session_state.username = name.strip()
                create_new_session()
                st.rerun()
            else:
                st.warning("名字不能为空")
    else:
        st.success(f"已登录：{st.session_state.username}")
        if st.button("退出登录"):
            st.session_state.username = ""
            st.rerun()

    st.divider()
    st.header("💬 会话记录")

    if st.button("➕ 新建会话", use_container_width=True):
        create_new_session()
        st.rerun()

    for s in st.session_state.sessions:
        is_current = s["session_id"] == st.session_state.current_session_id
        label = ("🟢 " if is_current else "⚪ ") + s["title"]
        if st.button(label, key=s["session_id"], use_container_width=True):
            st.session_state.current_session_id = s["session_id"]
            st.rerun()

    st.divider()
    if st.session_state.current_session_id:
        if st.button("🗑️ 清空当前会话历史", use_container_width=True):
            sid = st.session_state.current_session_id
            try:
                httpx.post(f"{API_BASE}/api/chat/reset",
                           params={"session_id": sid}, timeout=10)
            except Exception:
                pass
            st.session_state.messages[sid] = []
            st.rerun()

# ========== 右侧：聊天区 ==========
st.title("🛎️ 小秋秋智能客服（非流式）")
st.caption(
    "小秋秋是一款由 DeepSeek 大模型驱动的智能客服，支持多轮对话与会话管理。"
)

if not st.session_state.username:
    st.info("👈 请先在左侧栏登录，再开始对话")
    st.stop()

sid = st.session_state.current_session_id
messages = st.session_state.messages.get(sid, [])

# 渲染历史消息
for m in messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

# 输入框
prompt = st.chat_input("请输入你的问题...")
if prompt:
    # 第一条用户消息拿来当会话标题
    if not messages:
        title = prompt[:15] + ("..." if len(prompt) > 15 else "")
        for s in st.session_state.sessions:
            if s["session_id"] == sid:
                s["title"] = title

    # 1. 先显示用户消息
    st.session_state.messages[sid].append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # 2. 非流式：一次性请求，等完整回复返回后再渲染
    with st.chat_message("assistant"):
        with st.spinner("正在思考中..."):
            try:
                resp = httpx.post(
                    f"{API_BASE}/api/chat",
                    json={"message": prompt, "session_id": sid, "temperature": 0.7},
                    timeout=120.0,
                )
                resp.raise_for_status()
                body = resp.json()

                if body.get("code") != 0:
                    full_reply = f"❌ 后端返回错误：{body.get('msg')}"
                else:
                    full_reply = body["data"]["reply"]
            except Exception as e:
                full_reply = f"❌ 连接后端失败：{e}\n\n请确认 FastAPI 服务已在 8000 端口运行。"

        st.markdown(full_reply)
        st.session_state.messages[sid].append({"role": "assistant", "content": full_reply})