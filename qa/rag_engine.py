"""
RAG引擎模块
实现检索增强生成功能
"""
import json
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from datetime import datetime

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

import sys
sys.path.append(str(Path(__file__).parent.parent))
from config import (
    OPENAI_API_KEY,
    OPENAI_API_BASE,
    CHAT_MODEL,
    RAG_CONFIG
)
from .vector_store import VectorStore


# 系统提示模板
SYSTEM_PROMPT = """你是一个数据要素行业的专业问答助手。你的任务是基于提供的参考资料，准确、专业地回答用户关于数据要素的问题。

回答要求：
1. 基于参考资料进行回答，不要编造信息
2. 如果参考资料中没有相关信息，请诚实告知
3. 回答要专业、准确、有条理
4. 引用资料时标注序号，例如【资料1】【资料2】
5. 使用中文回答

参考资料：
{context}

请基于以上参考资料回答用户的问题。"""

# 回答模板
ANSWER_TEMPLATE = """基于参考资料，我为您解答如下：

{answer}

---
**信息来源**：
{sources}

**回答时间**：{timestamp}"""


class RAGEngine:
    """
    RAG引擎类
    实现检索增强生成功能
    """
    
    def __init__(
        self,
        vector_store: Optional[VectorStore] = None,
        chat_model: Optional[str] = None
    ):
        """
        初始化RAG引擎
        
        Args:
            vector_store: 向量存储实例
            chat_model: 聊天模型名称
        """
        self.vector_store = vector_store or VectorStore()
        self.chat_model = chat_model or CHAT_MODEL
        self.top_k = RAG_CONFIG["top_k"]
        self.score_threshold = RAG_CONFIG["score_threshold"]
        
        # 初始化LLM
        self.llm = ChatOpenAI(
            openai_api_key=OPENAI_API_KEY,
            openai_api_base=OPENAI_API_BASE,
            model_name=self.chat_model,
            temperature=0.7
        )
        
        # 对话历史
        self.conversation_history: List[Dict] = []
    
    def retrieve(self, query: str) -> List[Dict]:
        """
        检索相关文档
        
        Args:
            query: 查询文本
            
        Returns:
            检索结果列表
        """
        results = self.vector_store.similarity_search(
            query=query,
            k=self.top_k,
            score_threshold=self.score_threshold
        )
        return results
    
    def format_context(self, documents: List[Dict]) -> str:
        """
        格式化上下文

        Args:
            documents: 文档列表

        Returns:
            格式化后的上下文字符串
        """
        context_parts = []
        for i, doc in enumerate(documents, 1):
            meta = doc["metadata"]
            title = meta.get("title", "")
            source_name = meta.get("source_name", "")
            url = meta.get("url", "")
            content = doc["content"]

            # 构建可读的来源描述
            source_desc = source_name or Path(meta.get("source", "")).stem
            part = f"【资料{i}】\n来源：{source_desc}\n"
            if title:
                part += f"标题：{title}\n"
            if url:
                part += f"链接：{url}\n"
            part += f"内容：{content}\n"
            context_parts.append(part)

        return "\n".join(context_parts)
    
    def generate_answer(
        self, 
        query: str, 
        context: str
    ) -> str:
        """
        生成回答
        
        Args:
            query: 用户问题
            context: 上下文
            
        Returns:
            生成的回答
        """
        messages = [
            SystemMessage(content=SYSTEM_PROMPT.format(context=context)),
            HumanMessage(content=query)
        ]
        
        response = self.llm.invoke(messages)
        return response.content
    
    def format_sources(self, documents: List[Dict]) -> str:
        """
        格式化信息来源（显示给用户看）

        Args:
            documents: 文档列表

        Returns:
            格式化后的来源字符串
        """
        sources = []
        seen_sources = set()

        for doc in documents:
            meta = doc["metadata"]
            title = meta.get("title", "")
            source_name = meta.get("source_name", "")
            url = meta.get("url", "")

            if meta.get("file_type") == "news":
                # 新闻类：显示文章标题 + 来源网站（可点击链接）
                if url:
                    entry = f"- [「{title}」]({url}) — {source_name}" if title and source_name else f"- [{url}]({url})"
                elif title and source_name:
                    entry = f"- 「{title}」 来自 {source_name}"
                elif title:
                    entry = f"- 「{title}」"
                else:
                    entry = f"- 采集数据"
            else:
                # 报告类：显示章节标题 + 报告名称
                report_name = Path(meta.get("source", "")).stem
                if title:
                    entry = f"- 《{title}》 — {report_name}"
                else:
                    entry = f"- {report_name}"

            source_key = f"{meta.get('source', '')}_{title}_{url}"
            if source_key not in seen_sources:
                seen_sources.add(source_key)
                sources.append(entry)

        return "\n".join(sources) if sources else "未找到明确来源"
    
    def _enrich_source_links(self, answer: str, documents: List[Dict]) -> str:
        """
        将回答中的「资料N」替换为可点击的 markdown 链接（兜底处理）

        Args:
            answer: 原始回答
            documents: 检索到的文档列表

        Returns:
            替换后的回答
        """
        import re

        def _replacer(match):
            idx = int(match.group(1)) - 1
            if 0 <= idx < len(documents):
                url = documents[idx]["metadata"].get("url", "")
                if url:
                    return f"[【资料{match.group(1)}】]({url})"
            return match.group(0)

        return re.sub(r'[【\[]资料(\d+)[】\]]', _replacer, answer)

    def query(
        self,
        question: str,
        with_history: bool = False
    ) -> Dict:
        """
        执行问答
        
        Args:
            question: 用户问题
            with_history: 是否包含对话历史
            
        Returns:
            包含回答和元数据的字典
        """
        start_time = datetime.now()
        
        # 检索相关文档
        documents = self.retrieve(question)
        
        if not documents:
            return {
                "question": question,
                "answer": "抱歉，我在知识库中没有找到与您问题相关的信息。请尝试换一种方式提问，或者问题可能超出了数据要素行业的范围。",
                "sources": [],
                "confidence": 0.0,
                "response_time": (datetime.now() - start_time).total_seconds()
            }
        
        # 格式化上下文
        context = self.format_context(documents)
        
        # 生成回答
        raw_answer = self.generate_answer(question, context)
        raw_answer = self._enrich_source_links(raw_answer, documents)

        # 格式化来源
        sources = self.format_sources(documents)
        
        # 计算置信度（基于检索分数）
        avg_score = sum(doc.get("score", 0) for doc in documents) / len(documents)
        confidence = min(1.0, avg_score)  # 简单的置信度计算
        
        # 格式化最终回答
        formatted_answer = ANSWER_TEMPLATE.format(
            answer=raw_answer,
            sources=sources,
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
        
        # 保存到对话历史
        if with_history:
            self.conversation_history.append({
                "question": question,
                "answer": formatted_answer,
                "timestamp": datetime.now().isoformat()
            })
        
        return {
            "question": question,
            "answer": formatted_answer,
            "sources": [doc["metadata"] for doc in documents],
            "confidence": confidence,
            "response_time": (datetime.now() - start_time).total_seconds(),
            "document_count": len(documents)
        }
    
    def clear_history(self):
        """
        清空对话历史
        """
        self.conversation_history = []

    def query_stream(self, question: str):
        """
        流式问答 - 逐 token 返回，提升交互体验

        Returns:
            (token_generator, metadata_dict_or_None)
        """
        start_time = datetime.now()

        # 检索相关文档
        documents = self.retrieve(question)

        if not documents:
            def _no_result():
                yield "抱歉，我在知识库中没有找到与您问题相关的信息。请尝试换一种方式提问。"
            return _no_result(), None

        # 格式化上下文
        context = self.format_context(documents)
        sources = self.format_sources(documents)

        # 计算置信度
        avg_score = sum(doc.get("score", 0) for doc in documents) / len(documents)
        confidence = min(1.0, avg_score)

        # 构建消息
        messages = [
            SystemMessage(content=SYSTEM_PROMPT.format(context=context)),
            HumanMessage(content=question)
        ]

        metadata = {
            "sources": sources,
            "sources_list": [doc["metadata"] for doc in documents],
            "confidence": confidence,
            "document_count": len(documents),
            "start_time": start_time
        }

        def _generate():
            for chunk in self.llm.stream(messages):
                if chunk.content:
                    yield chunk.content

        return _generate(), metadata

    def get_history(self) -> List[Dict]:
        """
        获取对话历史
        
        Returns:
            对话历史列表
        """
        return self.conversation_history


def create_rag_engine() -> RAGEngine:
    """
    创建RAG引擎的便捷函数
    
    Returns:
        RAG引擎实例
    """
    vector_store = VectorStore()
    
    # 尝试加载已有向量库
    if not vector_store.load_vectorstore():
        print("向量库未初始化，正在构建...")
        vector_store.build_vectorstore()
    
    return RAGEngine(vector_store=vector_store)


if __name__ == "__main__":
    # 测试RAG引擎
    engine = create_rag_engine()
    
    test_questions = [
        "数据资产入表是什么？财政部有什么规定？",
        "全国有哪些主要的数据交易所？各有什么特色？",
        "企业做数据资产化一般分几步？"
    ]
    
    for question in test_questions:
        print(f"\n{'='*60}")
        print(f"问题：{question}")
        print("="*60)
        
        result = engine.query(question)
        print(result["answer"])
        print(f"\n置信度：{result['confidence']:.2f}")
        print(f"响应时间：{result['response_time']:.2f}秒")
