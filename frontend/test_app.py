import streamlit as st
import requests
import json
import uuid

# ---------- 页面配置 ----------
st.set_page_config(
    page_title="🤖 智能客服系统",
    page_icon="💬",
    layout="centered"
)

# ---------- 标题 ----------
st.title("🤖 智能客服系统")
st.caption("💡 基于 DeepSeek + Function Calling 的智能客服助手")

# ---------- 初始化会话状态 ----------
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "👋 您好！我是智能客服小秋秋，很高兴为您服务！\n\n我可以帮您：\n📦 查询订单状态\n📱 查询产品信息\n🔧 处理退换货\n📞 转接人工客服"}
    ]

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())[:8]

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
        "查一下华为Mate80有货吗"
    ]
    for ex in examples:
        if st.button(ex, key=ex):
            st.session_state.messages.append({"role": "user", "content": ex})
            st.rerun()

    st.markdown("---")
    st.markdown("### 📊 系统状态")
    try:
        resp = requests.get("http://localhost:8000/health", timeout=2)
        if resp.status_code == 200:
            st.success("✅ 后端服务正常")
    except:
        st.error("❌ 后端服务未启动")

# ---------- 显示历史消息 ----------
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# ---------- 聊天输入 ----------
if prompt := st.chat_input("请输入您的问题..."):
    # 添加用户消息
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # 调用流式API
    with st.chat_message("assistant"):
        response_container = st.empty()
        full_response = ""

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
                for line in response.iter_lines():   # 逐行读取流式数据
                    if line:        # 跳过空行
                        line_str = line.decode('utf-8')  # bytes → 字符串
                        if line_str.startswith('data: '): # 只处理 data: 开头的行
                            data_str = line_str[6:] # 去掉 "data: " 前缀（6个字符）得到纯 JSON 字符串。
                            try:
                                data = json.loads(data_str)   # JSON 字符串 → 字典
                                content = data.get('content', '')  # 取出 content 字段
                                if content == '[DONE]':
                                    break
                                full_response += content
                                response_container.markdown(full_response + "▌")
                            except json.JSONDecodeError:
                                pass
                response_container.markdown(full_response)
            else:
                st.error(f"请求失败: {response.status_code}")
                full_response = "服务暂时不可用"
                response_container.markdown(full_response)

        except Exception as e:
            st.error(f"连接失败: {str(e)}")
            full_response = f"连接失败: {str(e)}"
            response_container.markdown(full_response)

        if full_response:
            st.session_state.messages.append({"role": "assistant", "content": full_response})

        st.rerun()