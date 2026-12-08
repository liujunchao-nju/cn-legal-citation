"""cn-legal-citation：按《法学引注手册》（第二版）生成中文法学脚注。"""

from __future__ import annotations

from .checker import check_many, check_one, summarize, to_html, to_markdown
from .docflow import check_document, document_report, document_report_html, rewrite_document
from .docio import (
    extract,
    extract_docx,
    extract_markdown,
    rewrite,
    rewrite_docx,
    rewrite_markdown,
)
from .formatter import cite, cite_many, render
from .importers import import_and_cite, import_references, parse_bibtex, parse_csl_json, parse_ris
from .parser import parse, parse_one
from .resolver import extract_inline_citations, resolve_sequence
from .rules import available_profiles, available_types, clear_cache, export_rules, load_profiles, load_rules

__version__ = "0.4.0"

__all__ = [
    "cite",
    "cite_many",
    "render",
    "load_rules",
    "load_profiles",
    "available_types",
    "available_profiles",
    "clear_cache",
    "export_rules",
    "parse",
    "parse_one",
    "check_one",
    "check_many",
    "summarize",
    "to_markdown",
    "to_html",
    "check_document",
    "document_report",
    "document_report_html",
    "rewrite_document",
    "extract",
    "extract_docx",
    "extract_markdown",
    "rewrite",
    "rewrite_docx",
    "rewrite_markdown",
    "parse_bibtex",
    "parse_csl_json",
    "parse_ris",
    "import_references",
    "import_and_cite",
    "resolve_sequence",
    "extract_inline_citations",
    "__version__",
]
