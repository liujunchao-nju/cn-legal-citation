"""v0.4.0 新特性测试：规则缓存性能、BibTeX/CSL-JSON/RIS 导入、同前注解析、正文扫描、HTML 报告与 MCP Server。"""

from __future__ import annotations

import json
import time

from cn_legal_citation import (
    cite,
    clear_cache,
    document_report_html,
    extract_inline_citations,
    import_and_cite,
    parse_bibtex,
    parse_csl_json,
    parse_ris,
    resolve_sequence,
    to_html,
)
from cn_legal_citation.cli import main as cli_main
from cn_legal_citation.mcp_server import handle_request
from make_docx_fixture import make_docx


def test_rule_cache_makes_repeated_cite_fast():
    clear_cache()
    sample = {"authors": ["王名扬"], "title": "美国行政法", "publisher": "中国法制出版社", "year": 1995, "pages": 18}
    # 预热一次
    assert cite("book", sample) == "王名扬:《美国行政法》,中国法制出版社1995年版,第18页。"
    t0 = time.perf_counter()
    for _ in range(200):
        cite("book", sample)
    elapsed = time.perf_counter() - t0
    assert elapsed < 1.0, f"缓存未生效，200 次 cite 耗时 {elapsed:.2f}s"


def test_bibtex_import_zh_and_en():
    bib = """
    @book{wang1995,
      author = {王名扬},
      title = {美国行政法},
      publisher = {中国法制出版社},
      year = {1995},
      pages = {18}
    }
    @article{sunstein1989,
      author = {Sunstein, Cass R.},
      title = {Interpreting Statutes in the Regulatory State},
      journal = {Harvard Law Review},
      volume = {103},
      pages = {405},
      year = {1989}
    }
    """
    parsed = parse_bibtex(bib)
    assert len(parsed) == 2
    assert parsed[0]["type"] == "book"
    assert parsed[1]["type"] == "en_article"
    out = import_and_cite(bib, fmt="bibtex")
    assert out[0]["citation"] == "王名扬:《美国行政法》,中国法制出版社1995年版,第18页。"
    assert "Cass R. Sunstein" in out[1]["citation"]
    assert "Harvard Law Review" in out[1]["citation"]


def test_csl_json_and_ris_import():
    csl = json.dumps([
        {
            "type": "article-journal",
            "author": [{"family": "季", "given": "卫东"}],
            "title": "法律程序的意义",
            "container-title": "中国社会科学",
            "issued": {"date-parts": [[1993]]},
            "issue": "1",
            "page": "83",
        }
    ], ensure_ascii=False)
    items = parse_csl_json(csl)
    assert items[0]["type"] == "journal"
    res = import_and_cite(csl, fmt="csl")
    assert "季卫东" in res[0]["citation"]
    assert "《中国社会科学》" in res[0]["citation"]

    ris = """TY  - JOUR
AU  - 何海波
TI  - 实质法治
JO  - 法学研究
PY  - 2018
IS  - 4
SP  - 3
ER  -
"""
    ris_items = parse_ris(ris)
    assert ris_items[0]["type"] == "journal"
    ris_out = import_and_cite(ris, fmt="ris", profile="faxue_yanjiu")
    assert "何海波：《实质法治》" in ris_out[0]["citation"]


def test_resolve_sequence_repeat_and_dangling_refs():
    notes = [
        "王名扬:《美国行政法》,中国法制出版社1995年版,第18页。",
        "王名扬:《美国行政法》,中国法制出版社1995年版,第25页。",
        "季卫东:《法律程序的意义》,载《中国社会科学》1993年第1期,第83页。",
        "王名扬:《美国行政法》,中国法制出版社1995年版,第90页。",
        "同前注〔99〕,第10页。",
    ]
    res = resolve_sequence(notes)
    assert res["first_count"] == 2
    assert res["repeat_count"] == 2
    assert res["items"][1]["kind"] == "consecutive"
    assert res["items"][1]["short_form"] == "同上注,第25页。"
    assert res["items"][3]["kind"] == "repeat"
    assert res["items"][3]["short_form"] == "同前注〔1〕,王名扬书,第90页。"
    assert len(res["issues"]) == 1
    assert res["issues"][0]["code"] == "invalid_cross_ref"


def test_extract_inline_citations():
    prose = (
        "依据《民法典》第585条第2款及《公司法》第16条，"
        "参照最高人民法院指导性案例27号、人民法院案例库2024-18-2-053-001，"
        "以及（2025）沪0117刑初373号判决。"
    )
    res = extract_inline_citations(prose)
    assert len(res["statutes"]) == 2
    assert len(res["cases"]) == 1
    assert len(res["guiding_cases"]) == 1
    assert len(res["case_db_ids"]) == 1
    assert res["total"] == 5


def test_html_report_self_contained(tmp_path):
    docx = tmp_path / "paper.docx"
    make_docx(docx, [
        "王名扬:《美国行政法》,中国法制出版社1995年版,第18页。",
        "张新宝：《侵权责任法》（第5版），中国人民大学出版社2020年版，第73-75页。",
    ])
    html_out = document_report_html(docx)
    assert "<!DOCTYPE html>" in html_out
    assert "http://" not in html_out and "https://" not in html_out
    assert "标点需规范化" in html_out


def test_mcp_server_protocol_and_tools():
    init = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init["result"]["serverInfo"]["name"] == "cn-legal-citation"
    listed = handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    names = {t["name"] for t in listed["result"]["tools"]}
    assert {"cite_format", "cite_parse", "cite_check", "cite_import", "cite_resolve_sequence", "cite_scan_text"} <= names

    called = handle_request({
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {
            "name": "cite_format",
            "arguments": {
                "type": "book",
                "data": {"authors": ["王名扬"], "title": "美国行政法", "publisher": "中国法制出版社", "year": 1995, "pages": 18},
                "profile": "faxue_yanjiu",
            },
        },
    })
    assert called["result"]["isError"] is False
    body = json.loads(called["result"]["content"][0]["text"])
    assert body["citation"] == "王名扬：《美国行政法》，中国法制出版社1995年版，第18页。"


def test_cli_new_subcommands(tmp_path, capsys):
    bib_file = tmp_path / "refs.bib"
    bib_file.write_text(
        "@book{w, author={王名扬}, title={美国行政法}, publisher={中国法制出版社}, year={1995}, pages={18}}",
        encoding="utf-8",
    )
    assert cli_main(["import", "--file", str(bib_file)]) == 0
    assert "王名扬:《美国行政法》" in capsys.readouterr().out

    prose_file = tmp_path / "essay.md"
    prose_file.write_text("详见《民法典》第585条与（2025）沪0117刑初373号。", encoding="utf-8")
    assert cli_main(["scan", "--file", str(prose_file)]) == 0
    assert "民法典" in capsys.readouterr().out
