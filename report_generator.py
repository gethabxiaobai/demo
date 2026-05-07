"""
行业分析报告生成器
基于采集数据，调用 LLM 分章节生成报告
策略：每章节用关键词筛选相关文章 → LLM 合成
"""
import json
import sys
from pathlib import Path
from datetime import datetime
from collections import defaultdict

from openai import OpenAI

sys.path.insert(0, str(Path(__file__).parent))
from config import OPENAI_API_KEY, OPENAI_API_BASE, CHAT_MODEL, DATA_DIR, REPORT_DIR

REPORT_DIR.mkdir(parents=True, exist_ok=True)

# ── 每章节的关键词和提示 ──

SECTIONS = [
    {
        "title": "一、行业概览",
        "keywords": [
            "数据要素", "数据资产化", "数据二十条", "国家数据局", "数据要素×",
            "数据交易", "数据确权"
        ],
        "prompt": """你是一位数据要素行业分析师。基于以下采集资讯，撰写报告章节「行业概览」，包含：
1. 数据要素的定义与独特属性（非竞争性、可复制性、正外部性）
2. 行业发展历程（2019年列为第五大生产要素、"数据二十条"、国家数据局成立、"数据要素×"行动计划、数据资产入表）
3. 市场规模与主要交易所概况

要求：
- 每条观点必须标注来源序号，如【1】【2】
- 使用中文，约600-800字
- 不编造信息，没有依据的内容不要写
- 如果资讯不足以支撑某个观点，就简化或跳过

下面每条资讯格式为「【序号N】标题：XXX | 来源：XXX | 链接：URL | 摘要：XXX」"""
    },
    {
        "title": "二、政策环境分析",
        "keywords": [
            "数据二十条", "国家数据局", "数据条例", "公共数据", "数据要素×",
            "数据产权", "数据跨境", "数据安全", "数据资产评估", "财政部"
        ],
        "prompt": """你是一位数据要素行业分析师。基于以下采集资讯，撰写报告章节「政策环境分析」，包含：
1. 国家层面政策体系（"二十条→国家数据局→数据要素×"三位一体框架）
2. 省市差异化路径（北京/上海/广东/贵州/浙江各自特点）
3. 政策趋势（从"建制度"到"促流通强应用"的演进）

要求：
- 每条观点必须标注来源序号，如【1】【2】
- 使用中文，约600-800字
- 不编造信息，没有依据的内容不要写"""
    },
    {
        "title": "三、市场实践扫描",
        "keywords": [
            "数据交易所", "数据产品", "数据交易", "数据资产化", "入表",
            "北京国际大数据交易所", "上海数据交易所", "深圳数据交易所",
            "广州数据交易所", "贵阳大数据交易所", "企业数据资产", "挂牌"
        ],
        "prompt": """你是一位数据要素行业分析师。基于以下采集资讯，撰写报告章节「市场实践扫描」，包含：
1. 五大交易所对比（北/上/深/广/贵，各交易所定位与特色）
2. 典型数据产品案例（金融风控、医疗AI、智慧城市等）
3. 企业数据资产化路径（盘点→治理→确权→评估→入表→运营六步）

要求：
- 每条观点必须标注来源序号，如【1】【2】
- 使用中文，约600-800字
- 不编造信息，没有依据的内容不要写"""
    },
    {
        "title": "四、关键玩家与KOL",
        "keywords": [
            "数据要素", "数据资产", "数据交易", "公众号", "报告",
            "行业分析", "趋势", "观点", "KOL", "数据要素×",
            "国家数据局", "公共数据"
        ],
        "prompt": """你是一位数据要素行业分析师。基于以下采集资讯和行业常识，撰写报告章节「关键玩家与KOL」，包含：
1. 值得关注的公众号/媒体推荐
2. 行业现状与核心观点摘要
3. 关键信息来源推荐

要求：
- 每条观点必须标注来源序号，如【1】【2】
- 使用中文，约500-600字
- 资讯是辅助参考，可以从你了解的行业常识中补充公号/KOL等信息"""
    },
    {
        "title": "五、趋势展望",
        "keywords": [
            "数据要素 趋势", "数据要素 报告", "数据资产 融资",
            "公共数据", "数据跨境", "隐私计算", "数据安全"
        ],
        "prompt": """你是一位数据要素行业分析师。基于以下采集资讯，撰写报告章节「趋势展望」，包含：
1. 未来1-2年五个关键方向
2. 三大机遇（政策红利、技术成熟、AI拉动需求）
3. 三大挑战（制度缺位、高质量数据短缺、人才缺口）

要求：
- 每条观点必须标注来源序号，如【1】【2】
- 使用中文，约500-600字
- 不编造信息，没有依据的内容不要写"""
    }
]


def search_articles(data: list, keywords: list, max_results: int = 25) -> list:
    """按关键词搜索相关文章，返回按相关性排序的结果"""
    scores = defaultdict(int)
    for i, item in enumerate(data):
        text = (item.get("title", "") + " " + item.get("summary", "")).lower()
        score = sum(1 for kw in keywords if kw.lower() in text)
        if score > 0:
            scores[i] = score
    # 按分数排序，取 top N
    sorted_idx = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)
    return [data[i] for i in sorted_idx[:max_results]]


def build_context(articles: list) -> str:
    """将文章列表格式化为 LLM 上下文字符串"""
    parts = []
    for i, a in enumerate(articles, 1):
        title = a.get("title", "")
        source = a.get("source", "")
        url = a.get("url", "")
        summary = a.get("summary", "") or a.get("content", "")[:300]
        parts.append(
            f"【序号{i}】标题：{title} | 来源：{source} | 链接：{url} | 摘要：{summary}"
        )
    return "\n\n".join(parts)


def generate_report():
    """主流程：分章节生成报告"""
    # 加载数据
    data_file = DATA_DIR / "news_data.json"
    if not data_file.exists():
        print("未找到数据文件，请先运行 collector/crawler.py")
        return

    with open(data_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    print(f"加载数据: {len(data)} 条")

    client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_API_BASE)

    full_report = []
    references = []  # 收集所有引用过的 URL

    for section in SECTIONS:
        print(f"\n{'='*40}")
        print(f"生成章节: {section['title']}")

        # 搜索相关文章
        articles = search_articles(data, section["keywords"])
        print(f"  匹配文章: {len(articles)} 条")

        if not articles:
            print("  跳过（无数据）")
            continue

        # 构建上下文
        context = build_context(articles)
        full_prompt = section["prompt"] + "\n\n资讯如下：\n\n" + context

        # 调用 LLM
        try:
            resp = client.chat.completions.create(
                model=CHAT_MODEL,
                messages=[
                    {"role": "system", "content": "你是一位专业的数据要素行业分析师。请严谨、准确地基于提供的资讯撰写报告章节。不编造任何信息。"},
                    {"role": "user", "content": full_prompt}
                ],
                temperature=0.5,
                max_tokens=2000
            )
            section_text = resp.choices[0].message.content
            full_report.append(f"## {section['title']}\n\n{section_text}\n")

            # 收集引用
            for a in articles[:15]:  # 只保留前15个作为引用来源
                url = a.get("url", "")
                if url in [r["url"] for r in references]:
                    continue
                references.append({
                    "url": url,
                    "title": a.get("title", ""),
                    "source": a.get("source", "")
                })

            print(f"  生成字数: {len(section_text)}")

        except Exception as e:
            print(f"  LLM 调用失败: {e}")
            continue

    # 组装最终报告
    date_str = datetime.now().strftime("%Y年%m月%d日")

    header = f"""# 数据要素行业现状与发展趋势报告

> 生成日期：{date_str} | 基于 {len(data)} 条采集数据

---

"""

    # 参考文献
    ref_section = "\n---\n\n## 参考文献\n\n"
    for i, ref in enumerate(references[:20], 1):
        title = ref["title"]
        url = ref["url"]
        source = ref["source"]
        ref_section += f"[{i}] [{title}]({url}) — {source}\n"

    footer = f"""

---

*声明：本报告基于采集数据分析生成，仅供参考，不构成投资建议。*
"""

    final_report = header + "\n".join(full_report) + ref_section + footer

    # 保存
    output_path = REPORT_DIR / "数据要素行业现状与发展趋势报告.md"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(final_report)

    print(f"\n{'='*40}")
    print(f"报告生成完成: {output_path}")
    print(f"总字数: {len(final_report)}")

    return final_report


if __name__ == "__main__":
    generate_report()
