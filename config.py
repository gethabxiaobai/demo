"""
项目配置文件
包含API配置、数据源配置、关键词配置等
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# 项目根目录
BASE_DIR = Path(__file__).parent

# API配置
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_API_BASE = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-large-zh-v1.5")
CHAT_MODEL = os.getenv("CHAT_MODEL", "deepseek-chat")

# 数据存储路径
DATA_DIR = BASE_DIR / "collector" / "data"
REPORT_DIR = BASE_DIR / "report"
VECTOR_DB_DIR = BASE_DIR / "qa" / "chroma_db_v2"

# 采集配置
CRAWLER_CONFIG = {
    "request_delay": 2,
    "timeout": 30,
    "max_retries": 3,
    "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

# 核心关键词配置
KEYWORDS = {
    "core_concepts": [
        "数据要素", "数据资产化", "数据资产入表", "数据确权",
        "数据产权", "数据交易", "数据治理", "公共数据",
        "企业数据", "个人数据", "数据产品", "数据服务"
    ],
    "policy_related": [
        "数据二十条", "数据要素×", "国家数据局", "大数据局",
        "数据条例", "数据资产评估", "数据资产登记", "数据知识产权",
        "数据要素 政策", "财政部 数据资产", "公共数据 管理",
        "数据要素 市场化 配置", "数据产权 制度"
    ],
    "market_related": [
        "数据交易所", "数据交易中心", "数据经纪", "数据撮合",
        "数据定价", "数据合规", "数据安全", "数据跨境"
    ],
    "institutions": [
        "北京国际大数据交易所", "上海数据交易所", "深圳数据交易所",
        "广州数据交易所", "贵阳大数据交易所", "海南国际知识产权交易所"
    ],
    "hot_keywords": [
        "公共数据授权运营", "数据要素市场化配置",
        "数据资本化", "数据财政", "数据要素流通",
        "财政部数据资产入表", "RWA数据资产", "数据信托"
    ],
    "insight_keywords": [
        "数据要素 行业分析", "数据资产化 案例", "数据交易 市场",
        "数据要素 趋势", "数据资产 融资", "数据要素 报告",
        "企业数据资产 实践", "数据要素 观点", "数据资产 入表 案例"
    ]
}

# 数据源配置
DATA_SOURCES = {
    "policy": [
        {
            "name": "国家数据局",
            "url": "https://www.nda.gov.cn",
            "type": "government"
        },
        {
            "name": "中国政府网-数据要素",
            "url": "https://www.gov.cn",
            "type": "government"
        },
        {
            "name": "广东省政务服务和数据管理局",
            "url": "https://zfsg.gd.gov.cn",
            "type": "government"
        },
        {
            "name": "山东省大数据局",
            "url": "https://bdb.shandong.gov.cn",
            "type": "government"
        },
        {
            "name": "贵州省大数据发展管理局",
            "url": "https://dsj.guizhou.gov.cn",
            "type": "government"
        },
        {
            "name": "浙江省大数据发展管理局",
            "url": "https://www.zj.gov.cn",
            "type": "government"
        },
        {
            "name": "北京市大数据中心",
            "url": "https://www.beijing.gov.cn",
            "type": "government"
        }
    ],
    "news": [
        {
            "name": "数据交易网",
            "url": "https://www.chinadep.com",
            "type": "industry"
        },
        {
            "name": "36氪",
            "url": "https://36kr.com",
            "type": "media"
        },
        {
            "name": "澎湃新闻",
            "url": "https://www.thepaper.cn",
            "type": "media"
        },
        {
            "name": "21世纪经济报道",
            "url": "https://www.21jingji.com",
            "type": "media"
        },
        {
            "name": "雪球",
            "url": "https://xueqiu.com",
            "type": "community"
        }
    ],
    "exchange": [
        {
            "name": "北京国际大数据交易所",
            "url": "https://www.bjidex.com",
            "type": "exchange"
        },
        {
            "name": "上海数据交易所",
            "url": "https://www.shdataexchange.com",
            "type": "exchange"
        },
        {
            "name": "深圳数据交易所",
            "url": "https://www.szdex.com",
            "type": "exchange"
        },
        {
            "name": "广州数据交易所",
            "url": "https://www.gdex.com",
            "type": "exchange"
        },
        {
            "name": "贵阳大数据交易所",
            "url": "https://www.gbdex.com",
            "type": "exchange"
        },
        {
            "name": "海南国际知识产权交易所",
            "url": "https://www.ipex.com",
            "type": "exchange"
        }
    ]
}

# RAG配置
RAG_CONFIG = {
    "chunk_size": 500,
    "chunk_overlap": 50,
    "top_k": 5,
    "score_threshold": 1.0
}
