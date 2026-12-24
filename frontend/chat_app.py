"""
小秋秋智能客服 - Streamlit 前端
左侧栏：登录 + 会话记录
右侧：对话窗口（流式输出）
"""
import json
import uuid

import streamlit as st
import httpx

# ========== 页面配置（必须是第一个 st 命令，只能调用一次） ==========
st.set_page_config(
    page_title="小秋秋智能客服",
    page_icon="🛎️",
    layout="wide"
)

API_BASE = "http://127.0.0.1:8000"

# ========== 初始化 session_state（刷新后自动恢复的状态） ==========
if "username" not in st.session_state:
    st.session_state.username = ""
if "sessions" not in st.session_state:
    # 会话列表：[{"session_id": "...", "title": "新会话"}]
    st.session_state.sessions = []
if "current_session_id" not in st.session_state:
    st.session_state.current_session_id = None
if "messages" not in st.session_state:
    # 每个会话的聊天记录：{session_id: [{"role": "user/assistant", "content": "..."}]}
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
                create_new_session()   # 登录后自动建第一个会话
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

    # 列出所有会话，点击切换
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
                # 调后端重置该 session_id 的历史
                httpx.post(f"{API_BASE}/api/chat/reset",
                           params={"session_id": sid}, timeout=10)
            except Exception:
                pass
            st.session_state.messages[sid] = []
            st.rerun()

# ========== 右侧：聊天区 ==========
st.title("🛎️ 小秋秋智能客服")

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

    # 2. 流式接收助手回复
    with st.chat_message("assistant"):
        placeholder = st.empty()
        full_reply = ""
        try:
            with httpx.stream(
                "POST",
                f"{API_BASE}/api/chat/stream",
                json={"message": prompt, "session_id": sid, "temperature": 0.7},
                timeout=120.0,   # 模型生成慢，超时给足
            ) as resp:
                for line in resp.iter_lines():
                    # SSE 格式：data: {"content": "...", "done": false}
                    if not line or not line.startswith("data: "):
                        continue
                    data = json.loads(line[6:])
                    chunk = data.get("content", "")
                    if chunk == "[DONE]":
                        break
                    full_reply += chunk
                    placeholder.markdown(full_reply + " ▌")   # 光标效果
        except Exception as e:
            full_reply = f"❌ 连接后端失败：{e}\n\n请确认 FastAPI 服务已在 8000 端口运行。"

        placeholder.markdown(full_reply)
        st.session_state.messages[sid].append({"role": "assistant", "content": full_reply})