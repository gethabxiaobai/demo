# 数据要素资讯采集与智能问答 Agent

数据要素行业的情报采集 → 报告生成 → 知识问答全流程系统。

---

## 项目结构

```
├── config.py                  # 全局配置（关键词、数据源、参数）
├── .env                       # API 密钥
├── requirements.txt           # Python 依赖
├── start.bat                  # 一键启动菜单（Windows）
│
├── collector/                 # ① 资讯采集
│   ├── crawler.py             #    多源爬虫（Bing 搜索 + 网站直爬）
│   └── data/news_data.json    #    采集数据（412 条）
│
├── report_generator.py        # ② 报告生成
├── report/                    #    生成的分析报告
│
├── qa/                        # ③ 知识问答
│   ├── app.py                 #    Streamlit Web 界面
│   ├── rag_engine.py          #    RAG 问答引擎
│   ├── vector_store.py        #    向量存储（ChromaDB）
│   └── chroma_db_v2/          #    向量库文件
│
└── scheduled_crawler.py       # 定时采集调度（每日 09:00）
```

---

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

### 2. 配置 API 密钥

创建 `.env` 文件（默认使用 DeepSeek，兼容 OpenAI 格式）：

```env
OPENAI_API_KEY=sk-your_key_here
OPENAI_API_BASE=https://api.deepseek.com/v1
CHAT_MODEL=deepseek-chat
EMBEDDING_MODEL=BAAI/bge-large-zh-v1.5
```

> 首次运行会自动下载 `bge-large-zh-v1.5` 嵌入模型（约 1.7GB）。

### 3. 采集资讯

```bash
# 手动采集一次
python collector/crawler.py

# 或启动定时任务（每天 09:00 自动执行）
python scheduled_crawler.py
```

结果保存到 `collector/data/news_data.json`。

### 4. 生成报告

```bash
python report_generator.py
```

报告输出到 `report/数据要素行业现状与发展趋势报告.md`。

### 5. 构建知识库 & 启动问答

```bash
# 命令行构建
python -c "from qa.vector_store import build_knowledge_base; build_knowledge_base()"

# 启动 Web 问答界面
streamlit run qa/app.py
```

浏览器打开 `http://localhost:8501`，界面内也可一键构建。

---

## 工作流程

```
网页/资讯  ──→  爬虫采集  ──→  向量化存储  ──→  RAG 问答
                  │
                  └──→  报告生成  ──→  行业分析报告
```

---

## 功能说明

### 一、资讯采集

爬虫按 4 个类别系统性采集，Bing 搜索为主、网站直爬为辅（知乎已设黑名单过滤）：

| 类别 | 内容 | 当前数据量 |
|------|------|-----------|
| 政策法规 | 国家/地方数据要素政策文件 | 251 条 |
| 行业资讯 | 数据交易、入表、资产化动态 | 103 条 |
| 市场实践 | 交易所动态、数据资产化案例 | 52 条 |
| 深度观点 | 行业分析、研究报告 | 6 条 |

50+ 组关键词（见 `config.py`），覆盖数据要素、数据资产入表、数据二十条、国家数据局、数据交易所等核心概念。

### 二、报告生成

`report_generator.py` 按关键词匹配相关文章，分章节调用 LLM 合成报告，包含 5 章：

- **行业概览** — 定义、历程、市场规模
- **政策环境分析** — 国家政策体系、省市差异、趋势
- **市场实践扫描** — 交易所对比、数据产品案例、企业资产化路径
- **关键玩家与 KOL** — 公众号 / 媒体 / 专家观点
- **趋势展望** — 未来方向、机遇与挑战

### 三、知识问答

基于 RAG（检索增强生成）的智能问答：

- **嵌入模型**：`BAAI/bge-large-zh-v1.5`
- **向量库**：ChromaDB
- **生成模型**：DeepSeek Chat
- **特色**：来源引用（可点击跳转）、置信度评分、流式输出

---

## 配置项

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `OPENAI_API_KEY` | API 密钥 | — |
| `OPENAI_API_BASE` | API 接口地址 | `https://api.deepseek.com/v1` |
| `CHAT_MODEL` | 对话模型 | `deepseek-chat` |
| `EMBEDDING_MODEL` | 嵌入模型 | `BAAI/bge-large-zh-v1.5` |
| `CRAWLER_CONFIG` | 爬虫参数 | 延迟 2s / 超时 30s / 重试 3 次 |
| `RAG_CONFIG` | 检索参数 | 分块 500 / 召回 5 / 阈值 0.7 |

---

## 定时采集

```bash
# Python 内置调度（每天 09:00，启动时立即执行一次）
python scheduled_crawler.py

# Windows 任务计划程序（创建基本任务，每日 09:00 执行 scheduled_crawler.py）

# Linux Crontab
0 9 * * * cd /path/to/project && python scheduled_crawler.py
```

---

## 技术栈

| 模块 | 技术 |
|------|------|
| 采集 | requests, BeautifulSoup, lxml |
| 嵌入 | BAAI/bge-large-zh-v1.5, sentence-transformers |
| 向量库 | ChromaDB |
| 对话 | OpenAI API, DeepSeek |
| 界面 | Streamlit |
| 调度 | schedule / Windows Task Scheduler / cron |

---

## 注意事项

1. 请求间隔默认 2 秒，采集时请勿调低延迟
2. API 密钥通过 `.env` 配置，不要提交到代码仓库
3. `bge-large-zh-v1.5` 约 1.7GB，首次运行需联网下载
4. 知乎已设黑名单，Bing `site:` 限制在某些地区无效
5. 采集数据仅供学习研究使用
