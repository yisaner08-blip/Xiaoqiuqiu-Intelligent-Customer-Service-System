import streamlit as st
import requests
import json
import uuid

# ---------- 页面配置 ----------
st.set_page_config(
    page_title="🤖 智能客服系统",
    page_icon="💬",
    layout="wide"
)

# ---------- 标题 ----------
st.title("🤖 智能客服系统")
st.caption("💡 基于 DeepSeek + 知识库检索的智能客服助手")

# ---------- 全局配色：统一气泡样式，深浅主题自适应 ----------
st.markdown(
    """
    <style>
        /* 统一气泡样式：用户和 AI 完全一致，只是位置不同 */
        .bubble {
            background-color: #ffffff;
            color: #262730;
            border: 1px solid #e6e8eb;
            border-radius: 14px;
            padding: 12px 16px;
            margin-bottom: 8px;
            line-height: 1.6;
            word-break: break-word;
            box-shadow: 0 1px 2px rgba(0,0,0,0.04);
        }
        /* 深色主题：统一深底浅字 */
        @media (prefers-color-scheme: dark) {
            .bubble {
                background-color: #1e1e24;
                color: #e6e8eb;
                border: 1px solid #33333d;
                box-shadow: 0 1px 2px rgba(0,0,0,0.3);
            }
        }
        /* 输入框圆角 */
        [data-testid="stChatInput"] {
            border-radius: 12px;
        }
    </style>
    """,
    unsafe_allow_html=True
)

# ---------- 气泡渲染工具 ----------
def _fmt(text: str) -> str:
    """保留换行"""
    return text.replace("\n", "<br>").replace("  ", "&nbsp;&nbsp;")

def render_bubble(content: str, role: str, cursor: bool = False):
    """统一渲染气泡：AI 靠左(70%)，用户靠右(70%)，样式完全一致"""
    text = content + ("▌" if cursor else "")
    html = f'<div class="bubble">{_fmt(text)}</div>'
    if role == "user":
        cols = st.columns([3, 7])
        with cols[1]:
            st.markdown(html, unsafe_allow_html=True)
    else:
        cols = st.columns([7, 3])
        with cols[0]:
            st.markdown(html, unsafe_allow_html=True)

# ---------- 初始化会话状态 ----------
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "👋 您好！我是智能客服小秋秋，很高兴为您服务！\n\n我可以帮您：\n📦 查询订单状态\n📱 查询产品信息\n🔧 处理退换货\n📞 转接人工客服"}
    ]

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())[:8]

if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None

# ---------- 侧边栏 ----------
with st.sidebar:
    st.markdown("### 🔧 设置")
    st.markdown(f"**会话ID**: `{st.session_state.session_id}`")

    if st.button("🔄 重置对话"):
        try:
            response = requests.get(
                f"http://localhost:8000/api/chat/reset",
                params={"session_id": st.session_state.session_id}
            )
            if response.status_code == 200:
                st.session_state.messages = [
                    {"role": "assistant", "content": "👋 对话已重置，有什么可以帮您的？"}
                ]
                st.rerun()
        except Exception as e:
            st.error(f"重置失败: {str(e)}")

    st.markdown("---")
    st.markdown("### 💡 示例提问")
    examples = [
        "帮我查一下订单ORD001",
        "iPhone 15 Pro多少钱？",
        "查一下华为Mate80有货吗",
        "你们公司成立多久了？"
    ]
    for ex in examples:
        if st.button(ex, key=ex):
            st.session_state.pending_prompt = ex
            st.rerun()

    st.markdown("---")
    st.markdown("### 📊 系统状态")
    try:
        resp = requests.get("http://localhost:8000/health", timeout=2)
        if resp.status_code == 200:
            info = resp.json().get("data", {})
            st.success("✅ 后端服务正常")
            st.caption(f"模式: {info.get('mode', '?')} ｜ 联网搜索: {'✅' if info.get('web_search') else '❌'}")
    except:
        st.error("❌ 后端服务未启动")

# ---------- 联网附带开关（固定在聊天区上方，不随对话滚动） ----------
col_left, col_right = st.columns([8, 2])
with col_right:
    web_toggle = st.checkbox(
        "🌐 联网搜索",
        value=False,
        help="附带功能：开启后回答会额外参考 Bing 实时搜索结果，并展示来源链接"
    )

# ---------- 显示历史消息（统一气泡，AI 左 / 用户右） ----------
for message in st.session_state.messages:
    render_bubble(message["content"], message["role"])

# ---------- 聊天输入（输入框或示例按钮触发） ----------
prompt = st.chat_input("请输入您的问题...") or st.session_state.pending_prompt
st.session_state.pending_prompt = None

if prompt:
    # 用户消息靠右
    st.session_state.messages.append({"role": "user", "content": prompt})
    render_bubble(prompt, "user")

    # AI 回答靠左
    cols = st.columns([7, 3])
    with cols[0]:
        response_container = st.empty()
        full_response = ""

        # —— 开启联网：知识库 + 联网融合同步接口 ——
        if web_toggle:
            try:
                with st.spinner("🔎 正在检索知识库并联网搜索..."):
                    resp = requests.post(
                        "http://localhost:8000/api/chat/search",
                        json={
                            "message": prompt,
                            "session_id": st.session_state.session_id,
                            "temperature": 0.7
                        },
                        timeout=60
                    )
                data = resp.json().get("data", {})
                full_response = data.get("reply", "") or "（未获得回答）"
                response_container.markdown(
                    f'<div class="bubble">{_fmt(full_response)}</div>',
                    unsafe_allow_html=True
                )

                kb_sources = data.get("kb_sources", [])
                web_sources = data.get("web_sources", [])
                if kb_sources or web_sources:
                    with st.expander("📚 引用来源（知识库 + 联网）"):
                        if kb_sources:
                            st.markdown("**🏢 公司知识库**")
                            for s in kb_sources:
                                st.markdown(f"- {s}")
                        if web_sources:
                            st.markdown("**🌐 联网搜索**")
                            for w in web_sources:
                                st.markdown(f"- [{w['title']}]({w['url']}) — {w['snippet']}")
            except Exception as e:
                full_response = f"连接失败: {str(e)}"
                response_container.markdown(
                    f'<div class="bubble">{_fmt(full_response)}</div>',
                    unsafe_allow_html=True
                )

        # —— 默认：知识库流式聊天 ——
        else:
            try:
                response = requests.post(
                    "http://localhost:8000/api/chat/stream",
                    json={
                        "message": prompt,
                        "session_id": st.session_state.session_id,
                        "temperature": 0.7
                    },
                    stream=True,
                    timeout=60
                )

                if response.status_code == 200:
                    for line in response.iter_lines():
                        if line:
                            line_str = line.decode('utf-8')
                            if line_str.startswith('data: '):
                                data_str = line_str[6:]
                                try:
                                    data = json.loads(data_str)
                                    content = data.get('content', '')
                                    if content == '[DONE]':
                                        break
                                    full_response += content
                                    response_container.markdown(
                                        f'<div class="bubble">{_fmt(full_response)}▌</div>',
                                        unsafe_allow_html=True
                                    )
                                except json.JSONDecodeError:
                                    pass
                    response_container.markdown(
                        f'<div class="bubble">{_fmt(full_response)}</div>',
                        unsafe_allow_html=True
                    )
                else:
                    full_response = f"服务异常: {response.status_code}"
                    response_container.markdown(
                        f'<div class="bubble">{_fmt(full_response)}</div>',
                        unsafe_allow_html=True
                    )

            except Exception as e:
                full_response = f"连接失败: {str(e)}"
                response_container.markdown(
                    f'<div class="bubble">{_fmt(full_response)}</div>',
                    unsafe_allow_html=True
                )

    if full_response:
        st.session_state.messages.append({"role": "assistant", "content": full_response})

    st.rerun()