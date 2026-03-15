"""Markdown 转 HTML 渲染模块。

轻量级 Markdown→HTML 转换，用于将报告内容渲染为完整 HTML 文档。
支持：h1-h4、加粗、斜体、代码、代码块、链接、无序/有序列表（- 和 *）、引用、表格、分隔线。
支持图表嵌入（ECharts）。
"""

from __future__ import annotations

import html
import json
import re
from typing import Any


# 图表数据占位符
_CHART_PLACEHOLDER = "<!--CHARTS_DATA-->"


def markdown_to_html(md: str, charts_data: list[dict[str, Any]] | None = None) -> str:
    """将 Markdown 文本转换为带样式的完整 HTML 文档。

    Args:
        md: Markdown 内容
        charts_data: 图表数据列表，用于嵌入 ECharts 图表

    Returns:
        完整的 HTML 文档
    """
    text = html.escape(md)

    text = _parse_code_blocks(text)
    text = _parse_tables(text)

    # 解析图表标记
    text = _parse_chart_markers(text)

    text = re.sub(r"^#### (.+)$", r"<h4>\1</h4>", text, flags=re.MULTILINE)
    text = re.sub(r"^### (.+)$", r"<h3>\1</h3>", text, flags=re.MULTILINE)
    text = re.sub(r"^## (.+)$", r"<h2>\1</h2>", text, flags=re.MULTILINE)
    text = re.sub(r"^# (.+)$", r"<h1>\1</h1>", text, flags=re.MULTILINE)

    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)

    text = re.sub(r"^[-*] (.+)$", r"<li>\1</li>", text, flags=re.MULTILINE)
    text = re.sub(r"((?:<li>.*</li>\n?)+)", r"<ul>\1</ul>", text)
    text = re.sub(r"^(\d+)\. (.+)$", r"<li data-ol>\2</li>", text, flags=re.MULTILINE)
    text = re.sub(
        r"((?:<li data-ol>.*</li>\n?)+)",
        lambda m: "<ol>" + m.group(0).replace(" data-ol", "") + "</ol>",
        text,
    )

    text = re.sub(r"^&gt; (.+)$", r"<blockquote>\1</blockquote>", text, flags=re.MULTILINE)
    text = re.sub(r"^---$", "<hr>", text, flags=re.MULTILINE)

    paragraphs = []
    for block in text.split("\n\n"):
        block = block.strip()
        if not block:
            continue
        if block.startswith("<"):
            paragraphs.append(block)
        else:
            paragraphs.append(f"<p>{block}</p>")

    body = "\n".join(paragraphs)
    return _wrap_html(body, charts_data or [])


def _parse_chart_markers(text: str) -> str:
    """解析图表标记。

    支持语法：:::chart(type=bar,title=标题,categories=a|b|c,values=1|2|3)
    """
    pattern = r":::chart\(([^)]+)\)"

    def replace(match):
        params = match.group(1)
        # 解析参数
        chart_id = f"chart_{hash(params) % 100000}"
        return f'<div class="chart-container" data-chart-id="{chart_id}" data-chart-params="{params}"></div>'

    return re.sub(pattern, replace, text)


def _render_charts(charts_data: list[dict[str, Any]]) -> str:
    """渲染图表容器和 ECharts 配置。"""
    if not charts_data:
        return ""

    charts_html = ['<div class="charts-section">']

    for i, chart in enumerate(charts_data):
        chart_id = f"chart_{i}"
        title_obj = chart.get("title", "")
        # title 可能是 ECharts 格式 {"text": "xxx"} 或旧格式字符串
        title_display = title_obj.get("text", title_obj) if isinstance(title_obj, dict) else title_obj
        title_safe = html.escape(str(title_display))

        # 是否为词云图（词云需在 echarts-wordcloud 加载后初始化）
        series_list = chart.get("series") or []
        is_wordcloud = any(
            s.get("type") == "wordCloud" for s in series_list if isinstance(s, dict)
        )
        wc_class = " chart-box-wordcloud" if is_wordcloud else ""

        # ECharts 配置
        config = json.dumps(chart, ensure_ascii=False)

        charts_html.append(f'''
        <div class="chart-card">
            <div class="chart-title">{title_safe}</div>
            <div id="{chart_id}" class="chart-box{wc_class}" data-chart-config='{config}'></div>
        </div>
        ''')

    charts_html.append('</div>')
    return "\n".join(charts_html)


def _parse_code_blocks(text: str) -> str:
    """处理 ``` 围栏代码块 → <pre><code>。"""
    def _replace(m):
        lang = m.group(1) or ""
        code = m.group(2)
        cls = f' class="language-{lang}"' if lang else ""
        return f"<pre><code{cls}>{code}</code></pre>"

    return re.sub(r"```(\w*)\n(.*?)```", _replace, text, flags=re.DOTALL)


def _parse_tables(text: str) -> str:
    """解析 Markdown 表格 → HTML <table>。"""
    lines = text.split("\n")
    result = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if (
            line.startswith("|")
            and i + 1 < len(lines)
            and re.match(r"^\|[\s:|-]+\|$", lines[i + 1].strip())
        ):
            header_cells = [c.strip() for c in line.split("|")[1:-1]]
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row_cells = [c.strip() for c in lines[i].strip().split("|")[1:-1]]
                rows.append(row_cells)
                i += 1
            thead = "".join(f"<th>{c}</th>" for c in header_cells)
            tbody = ""
            for row in rows:
                tbody += "<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>"
            result.append(f"<table><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table>")
        else:
            result.append(lines[i])
            i += 1
    return "\n".join(result)


def _wrap_html(body: str, charts_data: list[dict[str, Any]] = None) -> str:
    """将 HTML body 包装为完整文档。

    Args:
        body: HTML body 内容
        charts_data: 图表数据列表

    Returns:
        完整的 HTML 文档
    """
    # 注入图表
    charts_html = ""
    if charts_data:
        charts_html = _render_charts(charts_data)

    return f"""\
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ShopSight 分析报告</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/echarts-wordcloud@2.1.0/dist/echarts-wordcloud.min.js"></script>
<style>
  :root {{ --bg: #fff; --text: #111827; --muted: #6B7280; --border: #E5E7EB; --bg-alt: #F9FAFB; }}
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: -apple-system, "PingFang SC", "Noto Sans SC", "Microsoft YaHei", sans-serif;
         background: var(--bg); color: var(--text); line-height: 1.85;
         word-break: break-word; overflow-wrap: break-word; }}
  .container {{ max-width: 100%; padding: 2.5rem 3rem; }}
  h1 {{ font-family: 'Times New Roman', 'Noto Serif SC', serif;
       font-size: 1.6rem; color: var(--text); margin-bottom: 0.5rem;
       line-height: 1.35; letter-spacing: -0.01em; }}
  h2 {{ font-size: 1.15rem; margin-top: 2rem; padding-bottom: 0.5rem;
       border-bottom: 1px solid var(--border); color: var(--text); font-weight: 700; }}
  h3 {{ font-size: 1rem; margin-top: 1.3rem; color: #374151; font-weight: 600; }}
  h4 {{ font-size: 0.92rem; margin-top: 1rem; color: #4B5563; font-weight: 600; }}
  p {{ margin: 0.6rem 0; font-size: 0.92rem; color: #374151; }}
  a {{ color: #2563EB; text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
  ul {{ margin: 0.6rem 0 0.6rem 1.2rem; }}
  ol {{ margin: 0.6rem 0 0.6rem 1.4rem; }}
  li {{ margin: 0.3rem 0; font-size: 0.92rem; color: #374151; }}
  strong {{ color: var(--text); font-weight: 700; }}
  em {{ color: var(--muted); font-style: italic; }}
  blockquote {{ border-left: 3px solid #D1D5DB; padding: 0.6rem 1rem;
               margin: 0.8rem 0; background: var(--bg-alt);
               border-radius: 0 4px 4px 0; font-size: 0.88rem; color: var(--muted); }}
  hr {{ border: none; border-top: 1px solid var(--border); margin: 1.8rem 0; }}
  table {{ width: 100%; border-collapse: collapse; margin: 1rem 0; font-size: 0.85rem; }}
  th, td {{ padding: 0.55rem 0.9rem; border: 1px solid var(--border); text-align: left; }}
  th {{ background: var(--bg-alt); color: var(--text); font-weight: 600; font-size: 0.82rem; }}
  tr:nth-child(even) td {{ background: #FAFAFA; }}
  code {{ background: #F3F4F6; padding: 1px 6px; border-radius: 3px;
         font-family: 'JetBrains Mono', Consolas, monospace; font-size: 0.82rem; color: #374151; }}
  pre {{ background: #1F2937; color: #E5E7EB; padding: 1rem 1.2rem; border-radius: 6px;
        margin: 0.8rem 0; overflow-x: auto; font-size: 0.82rem; line-height: 1.6; }}
  pre code {{ background: none; padding: 0; color: inherit; font-size: inherit; }}
  /* 图表样式 */
  .charts-section {{ margin: 2rem 0; }}
  .chart-card {{ background: var(--bg-alt); border-radius: 12px; padding: 1.5rem; margin-bottom: 1.5rem; }}
  .chart-title {{ font-size: 1rem; font-weight: 600; color: var(--text); margin-bottom: 1rem; }}
  .chart-box {{ width: 100%; height: 350px; }}
  .chart-box-wordcloud {{ min-height: 320px; }}
  @media (max-width: 768px) {{ .chart-box {{ height: 280px; }} .chart-box-wordcloud {{ min-height: 260px; }} }}
</style>
</head>
<body>
<div class="container">
{body}
{charts_html}
</div>
<script>
  // ECharts 图表初始化：等待脚本与布局就绪（解决 iframe/srcdoc 下图表不显示）
  (function() {{
    function initCharts() {{
      if (typeof echarts === 'undefined') return;
      const charts = document.querySelectorAll('.chart-box');
      charts.forEach(function(el) {{
        const configStr = el.getAttribute('data-chart-config');
        if (!configStr) return;
        const isWordcloud = el.classList.contains('chart-box-wordcloud');
        function runInit() {{
          try {{
            const config = JSON.parse(configStr);
            const chart = echarts.init(el);
            chart.setOption(config);
            window.addEventListener('resize', function() {{ chart.resize(); }});
            setTimeout(function() {{ chart.resize(); }}, isWordcloud ? 300 : 150);
          }} catch(e) {{ console.error('Chart init error:', e); }}
        }}
        if (isWordcloud) {{
          // 词云依赖 echarts-wordcloud 插件，稍延后初始化确保插件已注册
          setTimeout(runInit, 80);
        }} else {{
          runInit();
        }}
      }});
    }}
    if (document.readyState === 'complete' && typeof echarts !== 'undefined') {{
      initCharts();
    }} else {{
      window.addEventListener('load', function() {{
        if (typeof echarts !== 'undefined') initCharts();
        else setTimeout(function() {{ initCharts(); }}, 100);
      }});
    }}
  }})();
</script>
</body>
</html>"""


def html_to_markdown(html: str) -> str:
    """将 HTML 转换为 Markdown（用于导出）。"""
    import re

    md = html

    # 移除 script 和 style 标签
    md = re.sub(r'<script[^>]*>.*?</script>', '', md, flags=re.DOTALL | re.IGNORECASE)
    md = re.sub(r'<style[^>]*>.*?</style>', '', md, flags=re.DOTALL | re.IGNORECASE)

    # 移除 div/span 等容器标签
    md = re.sub(r'</?div[^>]*>', '\n', md, flags=re.IGNORECASE)
    md = re.sub(r'</?span[^>]*>', '', md, flags=re.IGNORECASE)

    # 转换标题
    md = re.sub(r'<h1[^>]*>(.*?)</h1>', r'# \1\n\n', md, flags=re.DOTALL | re.IGNORECASE)
    md = re.sub(r'<h2[^>]*>(.*?)</h2>', r'## \1\n\n', md, flags=re.DOTALL | re.IGNORECASE)
    md = re.sub(r'<h3[^>]*>(.*?)</h3>', r'### \1\n\n', md, flags=re.DOTALL | re.IGNORECASE)
    md = re.sub(r'<h4[^>]*>(.*?)</h4>', r'#### \1\n\n', md, flags=re.DOTALL | re.IGNORECASE)

    # 转换段落
    md = re.sub(r'<p[^>]*>(.*?)</p>', r'\1\n\n', md, flags=re.DOTALL | re.IGNORECASE)

    # 转换加粗和斜体
    md = re.sub(r'<strong[^>]*>(.*?)</strong>', r'**\1**', md, flags=re.DOTALL | re.IGNORECASE)
    md = re.sub(r'<b[^>]*>(.*?)</b>', r'**\1**', md, flags=re.DOTALL | re.IGNORECASE)
    md = re.sub(r'<em[^>]*>(.*?)</em>', r'*\1*', md, flags=re.DOTALL | re.IGNORECASE)
    md = re.sub(r'<i[^>]*>(.*?)</i>', r'*\1*', md, flags=re.DOTALL | re.IGNORECASE)

    # 转换链接
    md = re.sub(r'<a[^>]*href="([^"]*)"[^>]*>(.*?)</a>', r'[\2](\1)', md, flags=re.DOTALL | re.IGNORECASE)

    # 转换列表
    md = re.sub(r'<li[^>]*>(.*?)</li>', r'- \1\n', md, flags=re.DOTALL | re.IGNORECASE)
    md = re.sub(r'</?ul[^>]*>', '\n', md, flags=re.IGNORECASE)
    md = re.sub(r'</?ol[^>]*>', '\n', md, flags=re.IGNORECASE)

    # 转换代码
    md = re.sub(r'<code[^>]*>(.*?)</code>', r'`\1`', md, flags=re.DOTALL | re.IGNORECASE)
    md = re.sub(r'<pre[^>]*><code[^>]*>(.*?)</code></pre>', r'```\n\1\n```', md, flags=re.DOTALL | re.IGNORECASE)

    # 转换引用
    md = re.sub(r'<blockquote[^>]*>(.*?)</blockquote>', r'> \1\n', md, flags=re.DOTALL | re.IGNORECASE)

    # 转换水平线
    md = re.sub(r'<hr[^>]*>', '\n---\n', md, flags=re.IGNORECASE)

    # 移除剩余标签
    md = re.sub(r'<[^>]+>', '', md)

    # 转换实体
    md = md.replace('&nbsp;', ' ')
    md = md.replace('&amp;', '&')
    md = md.replace('&lt;', '<')
    md = md.replace('&gt;', '>')
    md = md.replace('&quot;', '"')

    # 清理多余空行
    md = re.sub(r'\n{3,}', '\n\n', md)

    return md.strip()
