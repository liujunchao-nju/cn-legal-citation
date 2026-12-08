"""上下文引用链解析与正文引注扫描。

补齐传统单条格式化工具缺失的两大核心能力：
1. **再次引用 / 同前注解析**（《法学引注手册》第二版第 15-19 条）：
   跟踪整篇论文脚注序列中的首次引用，自动生成「同上注」「同前注〔N〕」「前引〔N〕，作者书/文」简写，
   并检测悬空交叉引用（如第 1 条写「同上注」或「同前注〔99〕」指向不存在的脚注）。
2. **正文内联引注扫描**（对标 Free Law Project eyecite）：
   从非结构化中文法律正文直接抽取法律条文、裁判文书案号、指导性案例与人民法院案例库编号。
"""

from __future__ import annotations

import re
from typing import Any

from .formatter import cite
from .parser import parse_one
from .rules import load_rules

__all__ = [
    "resolve_sequence",
    "extract_inline_citations",
]

_BOOK_LIKE = {"book", "en_book", "fr_book", "de_book", "it_book", "ru_book", "ja_book"}
_SHORT_REF_RE = re.compile(
    r"(?:同上注|见前注\s*[〔\[（(](\d+)[〕\]）)]|同前注\s*[〔\[（(](\d+)[〕\]）)]|前引\s*[〔\[（(](\d+)[〕\]）)])"
)

# 正文扫描模式
_STATUTE_RE = re.compile(
    r"《([^》]{2,40})》\s*第([零一二三四五六七八九十百千0-9]+条(?:之[一二三四五六七八九十]+)?(?:第[零一二三四五六七八九十0-9]+款)?(?:第[零一二三四五六七八九十0-9]+项)?)"
)
_CASE_NO_RE = re.compile(
    r"[（(]\d{4}[）)][\u4e00-\u9fff0-9]{1,12}?(?:刑|民|行|执|赔|知|破|海|仲|再|监|复|申|终|初|特)[\u4e00-\u9fff]{0,6}?第?\d+号"
)
_GUIDING_CASE_RE = re.compile(r"(?:最高人民法院|最高人民检察院)?指导性?案例\s*第?\s*(\d+)\s*号")
_CASE_DB_RE = re.compile(r"(?<!\d)(\d{4}-\d{2}-\d-\d{3}-\d{3})(?!\d)")


def _source_key(parsed_type: str | None, data: dict[str, Any]) -> tuple | None:
    if not parsed_type or not data:
        return None
    title = str(data.get("title") or data.get("case_name") or data.get("name") or "").strip()
    authors = tuple(str(a).strip() for a in (data.get("authors") or []) if str(a).strip())
    if not title:
        return None
    return (parsed_type, authors, title)


def _format_pages(pages: Any) -> str:
    if pages is None or str(pages).strip() == "":
        return ""
    s = str(pages).strip()
    if s.startswith("第") and s.endswith("页"):
        return s
    return f"第{s}页"


def resolve_sequence(
    footnotes: list[str],
    rules_dir=None,
    profile: str | None = None,
) -> dict[str, Any]:
    """解析整组脚注的首次引用与再次引用关系。

    返回：
    - ``items``: 每条脚注的分析结果，含 ``index``、``kind``（first/consecutive/repeat/short_ref/unparsed）、
      ``first_index``、``short_form``（规范简写建议）等；
    - ``issues``: 交叉引用错误列表（如第 1 条写「同上注」或指向未来/不存在脚注号）。
    """
    _, punctuation = load_rules(rules_dir, profile=profile)
    comma = punctuation.get("comma", ",")
    period = punctuation.get("period", "。")

    first_seen: dict[tuple, dict[str, Any]] = {}
    last_key: tuple | None = None
    items: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []

    for idx, raw in enumerate(footnotes, start=1):
        text = raw.strip()
        # 1. 检测已有简写交叉引用，核验编号合法性
        ref_m = _SHORT_REF_RE.search(text)
        if ref_m:
            target_str = ref_m.group(1) or ref_m.group(2) or ref_m.group(3)
            if target_str is None:
                # 「同上注」
                if idx == 1:
                    issues.append(
                        {"index": idx, "code": "dangling_ibid", "message": "第 1 条脚注不能使用「同上注」"}
                    )
                items.append(
                    {
                        "index": idx,
                        "text": text,
                        "kind": "short_ref",
                        "ref_index": idx - 1 if idx > 1 else None,
                        "short_form": text,
                    }
                )
            else:
                target_no = int(target_str)
                if target_no < 1 or target_no >= idx:
                    issues.append(
                        {
                            "index": idx,
                            "code": "invalid_cross_ref",
                            "message": f"第 {idx} 条引用前注〔{target_no}〕不合法（须指向 1 至 {idx - 1}）",
                        }
                    )
                items.append(
                    {
                        "index": idx,
                        "text": text,
                        "kind": "short_ref",
                        "ref_index": target_no,
                        "short_form": text,
                    }
                )
            continue

        parsed = parse_one(text)
        if not parsed.ok:
            last_key = None
            items.append(
                {
                    "index": idx,
                    "text": text,
                    "kind": "unparsed",
                    "type": None,
                    "short_form": text,
                }
            )
            continue

        ptype = parsed["type"]
        data = parsed["data"] or {}
        key = _source_key(ptype, data)
        page_str = _format_pages(data.get("pages") or data.get("page"))

        if key is None or key not in first_seen:
            if key is not None:
                first_seen[key] = {"index": idx, "type": ptype, "data": data}
            last_key = key
            try:
                rendered = cite(ptype, data, rules_dir=rules_dir, profile=profile)
            except Exception:
                rendered = text
            items.append(
                {
                    "index": idx,
                    "text": text,
                    "kind": "first",
                    "type": ptype,
                    "first_index": idx,
                    "short_form": rendered,
                }
            )
            continue

        # 再次引用
        first = first_seen[key]
        first_idx = first["index"]
        if key == last_key:
            # 紧邻上一条：同上注
            short = f"同上注{comma}{page_str}{period}" if page_str else f"同上注{period}"
            kind = "consecutive"
        else:
            # 隔条再次引用：同前注〔N〕，作者书/文，第X页。
            authors = data.get("authors") or []
            author_lead = f"{authors[0]}" if authors else ""
            genre_suffix = "书" if ptype in _BOOK_LIKE else "文"
            head = f"同前注〔{first_idx}〕"
            parts = [head]
            if author_lead:
                parts.append(f"{author_lead}{genre_suffix}")
            if page_str:
                parts.append(page_str)
            short = comma.join(parts) + period
            kind = "repeat"

        last_key = key
        items.append(
            {
                "index": idx,
                "text": text,
                "kind": kind,
                "type": ptype,
                "first_index": first_idx,
                "short_form": short,
            }
        )

    return {
        "total": len(footnotes),
        "first_count": sum(1 for i in items if i["kind"] == "first"),
        "repeat_count": sum(1 for i in items if i["kind"] in ("consecutive", "repeat")),
        "short_ref_count": sum(1 for i in items if i["kind"] == "short_ref"),
        "issues": issues,
        "items": items,
    }


def extract_inline_citations(text: str) -> dict[str, list[dict[str, Any]]]:
    """从任意中文法律正文中扫描抽取法律条文、裁判案号、指导性案例与案例库编号。"""
    statutes: list[dict[str, Any]] = []
    cases: list[dict[str, Any]] = []
    guiding_cases: list[dict[str, Any]] = []
    case_db_ids: list[dict[str, Any]] = []

    seen_s: set[str] = set()
    seen_c: set[str] = set()
    seen_g: set[str] = set()
    seen_db: set[str] = set()

    for lineno, line in enumerate(text.splitlines(), start=1):
        for m in _STATUTE_RE.finditer(line):
            raw = f"《{m.group(1)}》第{m.group(2)}"
            if raw not in seen_s:
                seen_s.add(raw)
                statutes.append({"law": m.group(1), "article": f"第{m.group(2)}", "raw": raw, "line": lineno})
        for m in _CASE_NO_RE.finditer(line):
            raw = m.group(0)
            if raw not in seen_c:
                seen_c.add(raw)
                cases.append({"case_number": raw, "line": lineno})
        for m in _GUIDING_CASE_RE.finditer(line):
            raw = m.group(0)
            if raw not in seen_g:
                seen_g.add(raw)
                guiding_cases.append({"number": int(m.group(1)), "raw": raw, "line": lineno})
        for m in _CASE_DB_RE.finditer(line):
            raw = m.group(1)
            if raw not in seen_db:
                seen_db.add(raw)
                case_db_ids.append({"database_number": raw, "line": lineno})

    return {
        "statutes": statutes,
        "cases": cases,
        "guiding_cases": guiding_cases,
        "case_db_ids": case_db_ids,
        "total": len(statutes) + len(cases) + len(guiding_cases) + len(case_db_ids),
    }
