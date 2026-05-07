"""
数据要素智能问答系统 - Streamlit Web应用
提供友好的问答界面，支持知识库管理
"""
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.append(str(Path(__file__).parent.parent))

import streamlit as st
from datetime import datetime
import json

from config import (
    OPENAI_API_KEY,
    CHAT_MODEL,
    EMBEDDING_MODEL,
    DATA_DIR,
    REPORT_DIR,
    VECTOR_DB_DIR
)
from qa.vector_store import VectorStore, build_knowledge_base
from qa.rag_engine import RAGEngine, create_rag_engine


# 页面配置
st.set_page_config(
    page_title="数据要素智能问答系统",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)


def init_session_state():
    """
    初始化会话状态
    """
    if "rag_engine" not in st.session_state:
        st.session_state.rag_engine = None
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "kb_built" not in st.session_state:
        st.session_state.kb_built = False


def build_knowledge_base_ui():
    """
    构建知识库的UI界面
    """
    st.subheader("📚 知识库管理")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("**数据源状态**")
        
        # 检查报告文件
        report_files = list(REPORT_DIR.glob("*.md")) if REPORT_DIR.exists() else []
        st.write(f"- 分析报告：{len(report_files)} 个")
        
        # 检查采集数据
        data_files = list(DATA_DIR.glob("*.json")) if DATA_DIR.exists() else []
        st.write(f"- 采集数据：{len(data_files)} 个")
        
        # 检查向量库
        vector_db_exists = VECTOR_DB_DIR.exists() and any(VECTOR_DB_DIR.iterdir())
        st.write(f"- 向量数据库：{'已构建' if vector_db_exists else '未构建'}")
    
    with col2:
        st.markdown("**操作**")
        
        if st.button("🔨 构建知识库", type="primary"):
            with st.spinner("正在构建知识库，请稍候..."):
                try:
                    vector_store = build_knowledge_base()
                    st.session_state.rag_engine = RAGEngine(vector_store=vector_store)
                    st.session_state.kb_built = True
                    st.success("✅ 知识库构建成功！")
                except Exception as e:
                    st.error(f"❌ 构建失败：{str(e)}")
        
        if st.button("🔄 重新构建"):
            with st.spinner("正在重新构建知识库..."):
                try:
                    # 清除旧数据
                    import shutil
                    if VECTOR_DB_DIR.exists():
                        shutil.rmtree(VECTOR_DB_DIR)
                    
                    vector_store = build_knowledge_base()
                    st.session_state.rag_engine = RAGEngine(vector_store=vector_store)
                    st.session_state.kb_built = True
                    st.success("✅ 知识库重新构建成功！")
                except Exception as e:
                    st.error(f"❌ 构建失败：{str(e)}")


def display_chat_message(role: str, content: str):
    """
    显示聊天消息
    
    Args:
        role: 角色（user/assistant）
        content: 消息内容
    """
    with st.chat_message(role):
        st.markdown(content)


def main():
    """
    主函数
    """
    init_session_state()
    
    # 侧边栏
    with st.sidebar:
        st.title("📊 数据要素智能问答")
        st.markdown("---")
        
        # API配置状态
        st.subheader("⚙️ 系统配置")
        api_configured = bool(OPENAI_API_KEY)
        if api_configured:
            st.success("✅ API已配置")
            st.write(f"- 模型：{CHAT_MODEL}")
            st.write(f"- 嵌入模型：{EMBEDDING_MODEL}")
        else:
            st.warning("⚠️ 请配置API密钥")
            st.markdown("""
            在项目根目录创建 `.env` 文件：
            ```
            OPENAI_API_KEY=your_key
            OPENAI_API_BASE=https://api.openai.com/v1
            ```
            """)
        
        st.markdown("---")
        
        # 知识库管理
        build_knowledge_base_ui()
        
        st.markdown("---")
        
        # 示例问题
        st.subheader("💡 示例问题")
        example_questions = [
            "数据资产入表是什么？财政部有什么规定？",
            "全国有哪些主要的数据交易所？",
            "企业做数据资产化一般分几步？",
            "数据要素行业有哪些值得关注的公众号？",
            "什么是数据二十条？"
        ]
        
        for q in example_questions:
            if st.button(q, key=f"example_{hash(q)}"):
                st.session_state.user_input = q
        
        st.markdown("---")
        
        # 清除对话
        if st.button("🗑️ 清除对话"):
            st.session_state.messages = []
            if st.session_state.rag_engine:
                st.session_state.rag_engine.clear_history()
            st.rerun()
    
    # 主界面
    st.title("💬 数据要素智能问答助手")
    st.markdown("""
    欢迎使用数据要素行业智能问答系统！我可以回答关于数据要素、数据资产化、数据交易等方面的问题。
    
    请先在侧边栏构建知识库，然后开始提问。
    """)
    
    # 显示历史消息
    for message in st.session_state.messages:
        display_chat_message(message["role"], message["content"])
    
    # 用户输入
    user_input = st.chat_input("请输入您的问题...")
    
    # 处理示例问题点击
    if hasattr(st.session_state, "user_input") and st.session_state.user_input:
        user_input = st.session_state.user_input
        st.session_state.user_input = None
    
    if user_input:
        # 显示用户消息
        display_chat_message("user", user_input)
        st.session_state.messages.append({"role": "user", "content": user_input})
        
        # 检查RAG引擎是否初始化
        if st.session_state.rag_engine is None:
            # 尝试加载已有向量库
            try:
                st.session_state.rag_engine = create_rag_engine()
                st.session_state.kb_built = True
            except Exception as e:
                st.error(f"请先构建知识库：{str(e)}")
                st.stop()
        
        # 流式生成回答
        try:
            with st.chat_message("assistant"):
                placeholder = st.empty()
                token_stream, metadata = st.session_state.rag_engine.query_stream(user_input)
                full_answer = ""
                for token in token_stream:
                    full_answer += token
                    placeholder.markdown(full_answer + "▌")

                # 流式完成后，将【资料N】替换为可点击链接
                if metadata and metadata.get("sources_list"):
                    full_answer = st.session_state.rag_engine._enrich_source_links(
                        full_answer,
                        [{"metadata": m} for m in metadata["sources_list"]]
                    )

                placeholder.markdown(full_answer)

            st.session_state.messages.append({"role": "assistant", "content": full_answer})

            # 显示元数据
            if metadata:
                elapsed = (datetime.now() - metadata["start_time"]).total_seconds()
                with st.expander("📊 回答详情"):
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("置信度", f"{metadata['confidence']:.2f}")
                    with col2:
                        st.metric("响应时间", f"{elapsed:.2f}秒")
                    with col3:
                        st.metric("参考文档数", metadata["document_count"])

                    if metadata.get("sources_list"):
                        st.markdown("**参考来源：**")
                        for src in metadata["sources_list"]:
                            title = src.get("title", "")
                            url = src.get("url", "")
                            source_name = src.get("source_name", "")
                            src_path = src.get("source", "未知来源")
                            if url and title:
                                st.markdown(f"- [「{title}」]({url}) — {source_name or src_path}")
                            elif url:
                                st.markdown(f"- [{url}]({url})")
                            else:
                                st.write(f"- {title or src_path}")

        except Exception as e:
            error_msg = f"抱歉，处理您的问题时出现错误：{str(e)}"
            display_chat_message("assistant", error_msg)
            st.session_state.messages.append({"role": "assistant", "content": error_msg})
        
        st.rerun()


if __name__ == "__main__":
    main()
