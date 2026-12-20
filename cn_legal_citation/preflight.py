"""Minimum fields for the eight interactive templates, shared with compare."""
from datetime import date
import re

REQUIRED = {
    "book": ["authors", "title", "year"],
    "journal": ["authors", "title", "journal", "year", "issue"],
    "newspaper": ["authors", "title", "newspaper", "year", "month", "day"],
    "thesis": ["authors", "title", "school", "year", "degree"],
    "wechat": ["authors", "title", "account", "year", "month", "day"],
    "legal": ["name", "article"],
    "case": ["court", "case_number", "document_type"],
    "en_article": ["authors", "title", "journal", "volume", "first_page", "year"],
}


def validate_entry(item):
    kind, data = item.get("type"), item.get("data")
    if not isinstance(kind, str) or not isinstance(data, dict):
        raise ValueError("条目需提供 type 和 data 对象")
    if kind not in REQUIRED:
        return
    for key in REQUIRED[kind]:
        value = data.get(key)
        if not value or not str(value).strip():
            raise ValueError(f"缺少字段 {key}")
        if key == "authors" and isinstance(value, list) and not all(
                isinstance(v, str) and v.strip() for v in value):
            raise ValueError("作者不能为空")
    if "year" not in REQUIRED[kind]:
        return
    year = str(data["year"])
    if not re.fullmatch(r"[1-9][0-9]{3}", year):
        raise ValueError("年份应为四位公历年份")
    if "day" in REQUIRED[kind]:
        try:
            date(int(year), int(str(data["month"])), int(str(data["day"])))
        except (ValueError, TypeError) as exc:
            raise ValueError("请核对年月日") from exc
