"""文本处理工具函数。

用于清理 LLM 输出、解析 JSON、提取内容等。
"""

from __future__ import annotations

import json
import re
from json.decoder import JSONDecodeError
from typing import Any


def clean_json_tags(text: str) -> str:
    """清理文本中的 JSON 标签。

    Args:
        text: 原始文本

    Returns:
        清理后的文本
    """
    # 移除 ```json 和 ``` 标签
    text = re.sub(r'```json\s*', '', text)
    text = re.sub(r'```\s*$', '', text)
    text = re.sub(r'```', '', text)
    return text.strip()


def clean_markdown_tags(text: str) -> str:
    """清理文本中的 Markdown 标签。

    Args:
        text: 原始文本

    Returns:
        清理后的文本
    """
    text = re.sub(r'```markdown\s*', '', text)
    text = re.sub(r'```\s*$', '', text)
    text = re.sub(r'```', '', text)
    return text.strip()


def remove_reasoning_from_output(text: str) -> str:
    """移除输出中的推理过程文本。

    Args:
        text: 原始文本

    Returns:
        清理后的文本
    """
    # 查找 JSON 开始位置
    json_start = -1
    for i, char in enumerate(text):
        if char in '{[':
            json_start = i
            break

    if json_start != -1:
        return text[json_start:].strip()

    # 移除常见的推理标识
    patterns = [
        r'(?:reasoning|推理|思考|分析)[:：]\s*.*?(?=\{|\[)',
        r'(?:explanation|解释|说明)[:：]\s*.*?(?=\{|\[)',
        r'^.*?(?=\{|\[)',
    ]

    for pattern in patterns:
        text = re.sub(pattern, '', text, flags=re.IGNORECASE | re.DOTALL)

    return text.strip()


def extract_clean_response(text: str) -> str:
    """从 LLM 输出中提取干净响应。

    Args:
        text: LLM 原始输出

    Returns:
        清理后的响应
    """
    text = remove_reasoning_from_output(text)
    text = clean_json_tags(text)
    text = clean_markdown_tags(text)
    return text.strip()


def fix_incomplete_json(text: str) -> str:
    """修复不完整的 JSON（缺少结尾的 } 或 ]）。

    Args:
        text: 可能不完整的 JSON 文本

    Returns:
        修复后的 JSON
    """
    open_braces = text.count('{')
    close_braces = text.count('}')
    open_brackets = text.count('[')
    close_brackets = text.count(']')

    # 补全大括号
    if open_braces > close_braces:
        text += '}' * (open_braces - close_braces)

    # 补全中括号
    if open_brackets > close_brackets:
        text += ']' * (open_brackets - close_brackets)

    return text


def parse_json_safely(text: str) -> dict | list | None:
    """安全解析 JSON，处理各种异常情况。

    Args:
        text: JSON 文本

    Returns:
        解析后的对象，失败返回 None
    """
    text = extract_clean_response(text)
    text = fix_incomplete_json(text)

    try:
        return json.loads(text)
    except JSONDecodeError:
        # 尝试提取第一个 JSON 对象
        match = re.search(r'\{[\s\S]*\}', text)
        if match:
            try:
                return json.loads(match.group())
            except JSONDecodeError:
                pass
    return None


def truncate_text(text: str, max_length: int = 1000, suffix: str = "...") -> str:
    """截断过长文本。

    Args:
        text: 原始文本
        max_length: 最大长度
        suffix: 截断后缀

    Returns:
        截断后的文本
    """
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def extract_numbers(text: str) -> list[float]:
    """从文本中提取所有数字。

    Args:
        text: 文本

    Returns:
        数字列表
    """
    pattern = r'-?\d+\.?\d*'
    matches = re.findall(pattern, text)
    return [float(m) for m in matches if m]


def extract_percentages(text: str) -> list[tuple[str, float]]:
    """提取文本中的百分比数据。

    Args:
        text: 文本

    Returns:
        [(描述, 百分比值), ...] 列表
    """
    pattern = r'(\d+(?:\.\d+)?)%'
    matches = re.findall(pattern, text)
    return [(m + "%", float(m)) for m in matches]


def clean_whitespace(text: str) -> str:
    """清理多余空白字符。

    Args:
        text: 原始文本

    Returns:
        清理后的文本
    """
    # 替换多个空白为单个空格
    text = re.sub(r'\s+', ' ', text)
    # 移除首尾空白
    return text.strip()


def strip_html_tags(text: str) -> str:
    """移除 HTML 标签。

    Args:
        text: HTML 文本

    Returns:
        纯文本
    """
    return re.sub(r'<[^>]+>', '', text)


def extract_urls(text: str) -> list[str]:
    """提取文本中的 URL。

    Args:
        text: 文本

    Returns:
        URL 列表
    """
    url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'
    return re.findall(url_pattern, text)


def normalize_line_endings(text: str) -> str:
    """标准化换行符。

    Args:
        text: 原始文本

    Returns:
        标准化后的文本
    """
    return text.replace('\r\n', '\n').replace('\r', '\n')
