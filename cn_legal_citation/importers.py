"""题录格式导入器：把 BibTeX、CSL-JSON（Zotero 导出）与 RIS（知网/CNKI 导出）
转换为 cn-legal-citation 标准条目，直接接入《法学引注手册》（第二版）确定性渲染引擎。

零第三方依赖，纯 Python 标准库实现。
"""

from __future__ import annotations

import json
import re
from typing import Any

from .formatter import cite_many

__all__ = [
    "parse_bibtex",
    "parse_csl_json",
    "parse_ris",
    "import_references",
    "import_and_cite",
]

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _is_cjk(*values: Any) -> bool:
    for val in values:
        if isinstance(val, list):
            if any(_CJK_RE.search(str(x)) for x in val):
                return True
        elif val and _CJK_RE.search(str(val)):
            return True
    return False


def _clean_bib_val(val: str) -> str:
    s = val.strip().rstrip(",").strip()
    while (s.startswith("{") and s.endswith("}")) or (s.startswith('"') and s.endswith('"')):
        s = s[1:-1].strip()
    s = re.sub(r"\s+", " ", s)
    return s.replace("{", "").replace("}", "")


def _split_bib_authors(raw: str) -> list[str]:
    if not raw:
        return []
    parts = re.split(r"\s+and\s+|[;；、]", raw.strip())
    authors: list[str] = []
    for part in parts:
        name = part.strip()
        if not name:
            continue
        # 处理 "Sunstein, Cass R." -> "Cass R. Sunstein"，中文名保持原序
        if "," in name and not _CJK_RE.search(name):
            bits = [b.strip() for b in name.split(",", 1)]
            if bits[1]:
                name = f"{bits[1]} {bits[0]}"
        authors.append(name)
    return authors


def _to_int_or_str(val: Any) -> Any:
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    if s.isdigit():
        return int(s)
    m = re.match(r"^(\d{4})", s)
    if m:
        return int(m.group(1))
    return s


def _normalize_pages(raw: Any) -> Any:
    if raw is None:
        return None
    s = str(raw).strip().replace("--", "-").replace("—", "-").replace("–", "-")
    if s.isdigit():
        return int(s)
    return s or None


def _bib_entry_to_item(entry_type: str, fields: dict[str, str]) -> dict[str, Any]:
    et = entry_type.lower()
    authors = _split_bib_authors(fields.get("author", ""))
    editors = _split_bib_authors(fields.get("editor", ""))
    title = fields.get("title", "")
    journal = fields.get("journal") or fields.get("journaltitle") or ""
    booktitle = fields.get("booktitle", "")
    publisher = fields.get("publisher", "")
    year = _to_int_or_str(fields.get("year") or fields.get("date"))
    volume = _to_int_or_str(fields.get("volume"))
    issue = _to_int_or_str(fields.get("number") or fields.get("issue"))
    pages = _normalize_pages(fields.get("pages"))
    url = fields.get("url", "")
    cjk = _is_cjk(title, journal, publisher, booktitle, authors)

    data: dict[str, Any] = {}
    if authors:
        data["authors"] = authors
    elif editors:
        data["authors"] = editors
    if title:
        data["title"] = title

    if et in ("article",):
        if cjk:
            if journal:
                data["journal"] = journal
            if year is not None:
                data["year"] = year
            if issue is not None:
                data["issue"] = issue
            if volume is not None:
                data["volume"] = volume
            if pages is not None:
                data["pages"] = pages
            return {"type": "journal", "data": data}
        if journal:
            data["journal"] = journal
        if volume is not None:
            data["volume"] = volume
        if year is not None:
            data["year"] = year
        if pages is not None:
            first = str(pages).split("-")[0].strip()
            data["first_page"] = int(first) if first.isdigit() else first
            if "-" in str(pages):
                data["pinpoint"] = str(pages)
        return {"type": "en_article", "data": data}

    if et in ("book", "mvbook"):
        if publisher:
            data["publisher"] = publisher
        if year is not None:
            data["year"] = year
        if fields.get("edition"):
            data["edition"] = fields["edition"]
        if pages is not None:
            data["pages"] = pages
        if fields.get("translator"):
            data["translator"] = fields["translator"]
        if cjk:
            return {"type": "book", "data": data}
        return {"type": "en_book", "data": data}

    if et in ("incollection", "inbook"):
        if booktitle:
            data["collection"] = booktitle
        if editors:
            data["editors"] = editors
        if publisher:
            data["publisher"] = publisher
        if year is not None:
            data["year"] = year
        if pages is not None:
            data["pages"] = pages
        return {"type": "collection" if cjk else "en_book", "data": data}

    if et in ("phdthesis", "mastersthesis", "thesis"):
        if fields.get("school") or fields.get("institution"):
            data["school"] = fields.get("school") or fields.get("institution")
        if year is not None:
            data["year"] = year
        data["degree"] = "博士" if et == "phdthesis" else "硕士"
        if pages is not None:
            data["pages"] = pages
        return {"type": "thesis", "data": data}

    if et in ("inproceedings", "conference"):
        if booktitle:
            data["conference"] = booktitle
        if year is not None:
            data["year"] = year
        if pages is not None:
            data["pages"] = pages
        return {"type": "conference", "data": data}

    if et in ("techreport", "report"):
        if fields.get("institution") or fields.get("organization") or publisher:
            data["institution"] = fields.get("institution") or fields.get("organization") or publisher
        if year is not None:
            data["year"] = year
        if pages is not None:
            data["pages"] = pages
        return {"type": "report", "data": data}

    if et in ("standard",):
        if fields.get("number"):
            data["code"] = fields["number"]
        if year is not None:
            data["year"] = year
        return {"type": "standard", "data": data}

    if et in ("legislation", "statute"):
        if year is not None:
            data["year"] = year
        if fields.get("number"):
            data["number"] = fields["number"]
        return {"type": "legal" if cjk else "foreign_law", "data": data}

    if et in ("online", "misc", "electronic"):
        if fields.get("organization") or fields.get("howpublished"):
            data["website"] = fields.get("organization") or fields.get("howpublished")
        if url:
            data["url"] = url
        if year is not None:
            data["year"] = year
        return {"type": "online" if cjk else "en_online", "data": data}

    # 默认按图书处理
    if publisher:
        data["publisher"] = publisher
    if year is not None:
        data["year"] = year
    if pages is not None:
        data["pages"] = pages
    return {"type": "book" if cjk else "en_book", "data": data}


def parse_bibtex(text: str) -> list[dict[str, Any]]:
    """解析 BibTeX 文本，返回 ``[{"type": ..., "data": {...}}]`` 列表。"""
    items: list[dict[str, Any]] = []
    pos = 0
    n = len(text)
    header_re = re.compile(r"@([A-Za-z]+)\s*\{\s*([^,\s]+)\s*,", re.S)

    while pos < n:
        m = header_re.search(text, pos)
        if not m:
            break
        entry_type = m.group(1)
        body_start = m.end()
        depth = 1
        i = body_start
        while i < n and depth > 0:
            ch = text[i]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
            i += 1
        body = text[body_start : i - 1]
        pos = i

        if entry_type.lower() in ("comment", "preamble", "string"):
            continue

        fields: dict[str, str] = {}
        # 逐字段解析 key = {value} / "value" / bareword
        j = 0
        blen = len(body)
        while j < blen:
            km = re.match(r"[\s,]*([A-Za-z_][A-Za-z0-9_-]*)\s*=\s*", body[j:])
            if not km:
                break
            key = km.group(1).lower()
            j += km.end()
            if j >= blen:
                break
            if body[j] == "{":
                d = 1
                k = j + 1
                while k < blen and d > 0:
                    if body[k] == "{":
                        d += 1
                    elif body[k] == "}":
                        d -= 1
                    k += 1
                fields[key] = _clean_bib_val(body[j:k])
                j = k
            elif body[j] == '"':
                k = j + 1
                while k < blen:
                    if body[k] == '"' and body[k - 1] != "\\":
                        k += 1
                        break
                    k += 1
                fields[key] = _clean_bib_val(body[j:k])
                j = k
            else:
                k = j
                while k < blen and body[k] not in ",\n\r":
                    k += 1
                fields[key] = _clean_bib_val(body[j:k])
                j = k
        items.append(_bib_entry_to_item(entry_type, fields))
    return items


def _csl_authors(raw: Any) -> list[str]:
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    for person in raw:
        if not isinstance(person, dict):
            continue
        if person.get("literal"):
            out.append(str(person["literal"]).strip())
            continue
        family = str(person.get("family") or "").strip()
        given = str(person.get("given") or "").strip()
        if _CJK_RE.search(family + given):
            out.append(f"{family}{given}")
        elif given and family:
            out.append(f"{given} {family}")
        elif family or given:
            out.append(family or given)
    return [a for a in out if a]


def _csl_year(entry: dict[str, Any]) -> int | None:
    issued = entry.get("issued") or {}
    parts = issued.get("date-parts")
    if isinstance(parts, list) and parts and isinstance(parts[0], list) and parts[0]:
        try:
            return int(parts[0][0])
        except (TypeError, ValueError):
            return None
    if issued.get("raw"):
        m = re.search(r"(\d{4})", str(issued["raw"]))
        if m:
            return int(m.group(1))
    return None


def parse_csl_json(payload: str | list | dict) -> list[dict[str, Any]]:
    """解析 Zotero / Pandoc 导出的 CSL-JSON，返回标准条目列表。"""
    obj = json.loads(payload) if isinstance(payload, str) else payload
    entries = obj if isinstance(obj, list) else [obj]
    items: list[dict[str, Any]] = []

    for entry in entries:
        if not isinstance(entry, dict):
            continue
        ctype = str(entry.get("type") or "book").lower()
        authors = _csl_authors(entry.get("author"))
        editors = _csl_authors(entry.get("editor"))
        title = str(entry.get("title") or "").strip()
        container = str(entry.get("container-title") or "").strip()
        publisher = str(entry.get("publisher") or "").strip()
        year = _csl_year(entry)
        volume = _to_int_or_str(entry.get("volume"))
        issue = _to_int_or_str(entry.get("issue"))
        pages = _normalize_pages(entry.get("page"))
        url = str(entry.get("URL") or entry.get("url") or "").strip()
        cjk = _is_cjk(title, container, publisher, authors)

        data: dict[str, Any] = {}
        if authors:
            data["authors"] = authors
        elif editors:
            data["authors"] = editors
        if title:
            data["title"] = title

        if ctype in ("article-journal", "article-magazine"):
            if container:
                data["journal"] = container
            if year is not None:
                data["year"] = year
            if volume is not None:
                data["volume"] = volume
            if issue is not None:
                data["issue"] = issue
            if cjk:
                if pages is not None:
                    data["pages"] = pages
                items.append({"type": "journal", "data": data})
            else:
                if pages is not None:
                    first = str(pages).split("-")[0].strip()
                    data["first_page"] = int(first) if first.isdigit() else first
                items.append({"type": "en_article", "data": data})
        elif ctype == "article-newspaper":
            if container:
                data["newspaper"] = container
            if year is not None:
                data["year"] = year
            if pages is not None:
                data["page"] = pages
            items.append({"type": "newspaper" if cjk else "en_periodical", "data": data})
        elif ctype == "chapter":
            if container:
                data["collection"] = container
            if editors:
                data["editors"] = editors
            if publisher:
                data["publisher"] = publisher
            if year is not None:
                data["year"] = year
            if pages is not None:
                data["pages"] = pages
            items.append({"type": "collection" if cjk else "en_book", "data": data})
        elif ctype == "thesis":
            if publisher:
                data["school"] = publisher
            if year is not None:
                data["year"] = year
            genre = str(entry.get("genre") or "")
            data["degree"] = "博士" if ("博" in genre or "phd" in genre.lower() or "doct" in genre.lower()) else "硕士"
            if pages is not None:
                data["pages"] = pages
            items.append({"type": "thesis", "data": data})
        elif ctype in ("webpage", "post-weblog"):
            if container:
                data["website"] = container
            if url:
                data["url"] = url
            if year is not None:
                data["year"] = year
            items.append({"type": "online" if cjk else "en_online", "data": data})
        elif ctype == "legislation":
            data = {"name": title}
            if entry.get("section"):
                data["article"] = str(entry["section"])
            items.append({"type": "legal", "data": data})
        elif ctype == "legal_case":
            data = {"case_name": title}
            if entry.get("authority"):
                data["court"] = str(entry["authority"])
            if entry.get("number"):
                data["case_number"] = str(entry["number"])
            items.append({"type": "case" if cjk else "en_case", "data": data})
        else:
            if publisher:
                data["publisher"] = publisher
            if year is not None:
                data["year"] = year
            if pages is not None:
                data["pages"] = pages
            if entry.get("edition"):
                data["edition"] = entry["edition"]
            items.append({"type": "book" if cjk else "en_book", "data": data})
    return items


def parse_ris(text: str) -> list[dict[str, Any]]:
    """解析 RIS 题录（知网 CNKI / EndNote 常用导出格式），返回标准条目列表。"""
    records: list[dict[str, list[str]]] = []
    current: dict[str, list[str]] = {}
    for line in text.splitlines():
        m = re.match(r"^([A-Z0-9]{2})\s{1,2}-\s*(.*)$", line.rstrip())
        if not m:
            continue
        tag, val = m.group(1), m.group(2).strip()
        if tag == "TY":
            if current:
                records.append(current)
            current = {"TY": [val]}
        elif tag == "ER":
            if current:
                records.append(current)
                current = {}
        else:
            current.setdefault(tag, []).append(val)
    if current:
        records.append(current)

    items: list[dict[str, Any]] = []
    for rec in records:
        ty = (rec.get("TY") or ["BOOK"])[0].upper()
        authors = rec.get("AU") or rec.get("A1") or []
        title = (rec.get("TI") or rec.get("T1") or [""])[0]
        journal = (rec.get("JO") or rec.get("JF") or rec.get("T2") or [""])[0]
        publisher = (rec.get("PB") or [""])[0]
        year = _to_int_or_str((rec.get("PY") or rec.get("Y1") or rec.get("DA") or [None])[0])
        volume = _to_int_or_str((rec.get("VL") or [None])[0])
        issue = _to_int_or_str((rec.get("IS") or [None])[0])
        sp = (rec.get("SP") or [""])[0]
        ep = (rec.get("EP") or [""])[0]
        pages = _normalize_pages(f"{sp}-{ep}" if sp and ep else (sp or None))
        url = (rec.get("UR") or [""])[0]
        cjk = _is_cjk(title, journal, publisher, authors)

        data: dict[str, Any] = {}
        if authors:
            data["authors"] = authors
        if title:
            data["title"] = title

        if ty in ("JOUR", "JFULL", "MGZN"):
            if journal:
                data["journal"] = journal
            if year is not None:
                data["year"] = year
            if volume is not None:
                data["volume"] = volume
            if issue is not None:
                data["issue"] = issue
            if cjk:
                if pages is not None:
                    data["pages"] = pages
                items.append({"type": "journal", "data": data})
            else:
                if pages is not None:
                    first = str(pages).split("-")[0].strip()
                    data["first_page"] = int(first) if first.isdigit() else first
                items.append({"type": "en_article", "data": data})
        elif ty == "THES":
            if publisher:
                data["school"] = publisher
            if year is not None:
                data["year"] = year
            data["degree"] = "博士"
            if pages is not None:
                data["pages"] = pages
            items.append({"type": "thesis", "data": data})
        elif ty == "NEWS":
            if journal:
                data["newspaper"] = journal
            if year is not None:
                data["year"] = year
            items.append({"type": "newspaper" if cjk else "en_periodical", "data": data})
        elif ty == "ELEC":
            if journal:
                data["website"] = journal
            if url:
                data["url"] = url
            if year is not None:
                data["year"] = year
            items.append({"type": "online" if cjk else "en_online", "data": data})
        else:
            if publisher:
                data["publisher"] = publisher
            if year is not None:
                data["year"] = year
            if pages is not None:
                data["pages"] = pages
            items.append({"type": "book" if cjk else "en_book", "data": data})
    return items


def _detect_format(text: str, filename: str | None = None) -> str:
    if filename:
        low = filename.lower()
        if low.endswith(".bib"):
            return "bibtex"
        if low.endswith(".ris"):
            return "ris"
        if low.endswith(".json"):
            return "csl"
    stripped = text.lstrip()
    if stripped.startswith(("[", "{")):
        return "csl"
    if stripped.startswith("@") or re.search(r"^\s*@[A-Za-z]+\s*\{", text, re.M):
        return "bibtex"
    if re.search(r"^TY\s{1,2}-", text, re.M):
        return "ris"
    raise ValueError("无法自动识别题录格式，请通过 fmt 参数指定 bibtex / csl / ris")


def import_references(text: str, fmt: str = "auto", filename: str | None = None) -> list[dict[str, Any]]:
    """统一入口：将 BibTeX / CSL-JSON / RIS 文本转换为标准条目列表。"""
    detected = _detect_format(text, filename) if fmt == "auto" else fmt.lower()
    if detected == "bibtex":
        return parse_bibtex(text)
    if detected in ("csl", "csl-json", "json"):
        return parse_csl_json(text)
    if detected == "ris":
        return parse_ris(text)
    raise ValueError(f"不支持的题录格式: {fmt}（可选 bibtex / csl / ris / auto）")


def import_and_cite(
    text: str,
    fmt: str = "auto",
    filename: str | None = None,
    rules_dir=None,
    profile: str | None = None,
) -> list[dict[str, Any]]:
    """导入题录并直接渲染为《法学引注手册》（第二版）脚注。"""
    items = import_references(text, fmt=fmt, filename=filename)
    rendered = cite_many(items, rules_dir=rules_dir, profile=profile)
    return [
        {"type": item["type"], "data": item["data"], "citation": line}
        for item, line in zip(items, rendered)
    ]
