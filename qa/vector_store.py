"""
向量存储模块
实现文档向量化、存储和检索功能
"""
import json
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma

import sys
sys.path.append(str(Path(__file__).parent.parent))

import warnings
warnings.filterwarnings("ignore", message="The class `Chroma` was deprecated")
from config import (
    EMBEDDING_MODEL,
    VECTOR_DB_DIR,
    DATA_DIR,
    REPORT_DIR,
    RAG_CONFIG
)


class VectorStore:
    """
    向量存储管理类
    负责文档的向量化、存储和检索
    """
    
    def __init__(
        self,
        persist_directory: Optional[Path] = None,
        embedding_model: Optional[str] = None
    ):
        """
        初始化向量存储
        
        Args:
            persist_directory: 向量数据库持久化目录
            embedding_model: 嵌入模型名称
        """
        self.persist_directory = persist_directory or VECTOR_DB_DIR
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        
        self.embedding_model = embedding_model or EMBEDDING_MODEL
        self.chunk_size = RAG_CONFIG["chunk_size"]
        self.chunk_overlap = RAG_CONFIG["chunk_overlap"]
        
        # 初始化嵌入模型（本地 HuggingFace 模型，兼容 DeepSeek 无嵌入 API）
        model_kwargs = {'device': 'cpu'}
        encode_kwargs = {'normalize_embeddings': True}
        self.embeddings = HuggingFaceEmbeddings(
            model_name=self.embedding_model,
            model_kwargs=model_kwargs,
            encode_kwargs=encode_kwargs
        )
        
        # 初始化向量存储
        self.vectorstore: Optional[Chroma] = None
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            separators=["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""]
        )
    
    def load_documents_from_markdown(self, file_path: Path) -> List[Document]:
        """
        从Markdown文件加载文档
        
        Args:
            file_path: Markdown文件路径
            
        Returns:
            文档列表
        """
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        
        # 解析Markdown，提取标题作为元数据
        lines = content.split("\n")
        current_title = "未知标题"
        documents = []
        current_content = []
        
        for line in lines:
            if line.startswith("# "):
                # 一级标题
                if current_content:
                    doc = Document(
                        page_content="\n".join(current_content),
                        metadata={
                            "source": str(file_path),
                            "title": current_title,
                            "file_type": "markdown"
                        }
                    )
                    documents.append(doc)
                current_title = line[2:].strip()
                current_content = [line]
            elif line.startswith("## "):
                # 二级标题
                if current_content:
                    doc = Document(
                        page_content="\n".join(current_content),
                        metadata={
                            "source": str(file_path),
                            "title": current_title,
                            "file_type": "markdown"
                        }
                    )
                    documents.append(doc)
                current_title = line[3:].strip()
                current_content = [line]
            else:
                current_content.append(line)
        
        # 添加最后一个文档
        if current_content:
            doc = Document(
                page_content="\n".join(current_content),
                metadata={
                    "source": str(file_path),
                    "title": current_title,
                    "file_type": "markdown"
                }
            )
            documents.append(doc)
        
        return documents
    
    def load_documents_from_json(self, file_path: Path) -> List[Document]:
        """
        从JSON文件加载文档
        
        Args:
            file_path: JSON文件路径
            
        Returns:
            文档列表
        """
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        documents = []
        
        for item in data:
            # 构建文档内容
            content = f"标题：{item.get('title', '')}\n"
            if item.get('summary'):
                content += f"摘要：{item.get('summary')}\n"
            if item.get('content'):
                content += f"内容：{item.get('content')}\n"
            
            doc = Document(
                page_content=content,
                metadata={
                    "source": str(file_path),
                    "url": item.get("url", ""),
                    "category": item.get("category", ""),
                    "crawl_time": item.get("crawl_time", ""),
                    "file_type": "news",
                    "title": item.get("title", ""),
                    "source_name": item.get("source", "")
                }
            )
            documents.append(doc)
        
        return documents
    
    def load_all_documents(self) -> List[Document]:
        """
        加载所有文档（报告和采集数据）
        
        Returns:
            所有文档列表
        """
        all_documents = []
        
        # 加载报告文档
        report_dir = REPORT_DIR
        if report_dir.exists():
            for md_file in report_dir.glob("*.md"):
                try:
                    docs = self.load_documents_from_markdown(md_file)
                    all_documents.extend(docs)
                    print(f"已加载报告: {md_file.name}, 共 {len(docs)} 个文档片段")
                except Exception as e:
                    print(f"加载报告失败 {md_file}: {e}")
        
        # 加载采集数据
        data_dir = DATA_DIR
        if data_dir.exists():
            for json_file in data_dir.glob("*.json"):
                try:
                    docs = self.load_documents_from_json(json_file)
                    all_documents.extend(docs)
                    print(f"已加载数据: {json_file.name}, 共 {len(docs)} 个文档")
                except Exception as e:
                    print(f"加载数据失败 {json_file}: {e}")
        
        return all_documents
    
    def split_documents(self, documents: List[Document]) -> List[Document]:
        """
        将文档分割成更小的块
        
        Args:
            documents: 原始文档列表
            
        Returns:
            分割后的文档列表
        """
        split_docs = self.text_splitter.split_documents(documents)
        return split_docs
    
    def build_vectorstore(self, documents: Optional[List[Document]] = None):
        """
        构建向量存储
        
        Args:
            documents: 文档列表，如果为None则自动加载所有文档
        """
        if documents is None:
            documents = self.load_all_documents()
        
        if not documents:
            raise ValueError("没有可用的文档")
        
        # 分割文档
        split_docs = self.split_documents(documents)
        print(f"文档分割完成，共 {len(split_docs)} 个片段")
        
        # 构建向量存储
        self.vectorstore = Chroma.from_documents(
            documents=split_docs,
            embedding=self.embeddings,
            persist_directory=str(self.persist_directory)
        )
        print(f"向量存储已保存到: {self.persist_directory}")
    
    def load_vectorstore(self) -> bool:
        """
        加载已有的向量存储
        
        Returns:
            是否成功加载
        """
        try:
            self.vectorstore = Chroma(
                persist_directory=str(self.persist_directory),
                embedding_function=self.embeddings
            )
            return True
        except Exception as e:
            print(f"加载向量存储失败: {e}")
            return False
    
    def similarity_search(
        self, 
        query: str, 
        k: int = 5,
        score_threshold: float = 0.0
    ) -> List[Dict]:
        """
        相似度搜索
        
        Args:
            query: 查询文本
            k: 返回结果数量
            score_threshold: 分数阈值
            
        Returns:
            搜索结果列表
        """
        if self.vectorstore is None:
            if not self.load_vectorstore():
                raise ValueError("向量存储未初始化")
        
        # 使用相似度搜索
        results = self.vectorstore.similarity_search_with_score(query, k=k)
        
        formatted_results = []
        for doc, score in results:
            if score <= score_threshold:
                formatted_results.append({
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                    "score": float(score)
                })
        
        return formatted_results
    
    def get_retriever(self, k: int = 5):
        """
        获取检索器
        
        Args:
            k: 返回结果数量
            
        Returns:
            检索器对象
        """
        if self.vectorstore is None:
            if not self.load_vectorstore():
                raise ValueError("向量存储未初始化")
        
        return self.vectorstore.as_retriever(
            search_kwargs={"k": k}
        )
    
    def get_collection_stats(self) -> Dict:
        """
        获取向量库统计信息
        
        Returns:
            统计信息字典
        """
        if self.vectorstore is None:
            if not self.load_vectorstore():
                return {"status": "未初始化"}
        
        try:
            collection = self.vectorstore._collection
            count = collection.count()
            return {
                "status": "已初始化",
                "document_count": count,
                "persist_directory": str(self.persist_directory)
            }
        except Exception as e:
            return {"status": f"错误: {e}"}


def build_knowledge_base():
    """
    构建知识库的便捷函数
    """
    print("=" * 50)
    print("开始构建数据要素知识库...")
    print("=" * 50)
    
    vector_store = VectorStore()
    vector_store.build_vectorstore()
    
    stats = vector_store.get_collection_stats()
    print("\n知识库构建完成！")
    print(f"统计信息: {json.dumps(stats, ensure_ascii=False, indent=2)}")
    
    return vector_store


if __name__ == "__main__":
    build_knowledge_base()
