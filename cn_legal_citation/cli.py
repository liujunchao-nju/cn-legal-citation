"""命令行入口。

推荐用 JSON 文件传入文献信息，避免命令行引号转义的麻烦。
"""

from __future__ import annotations

import argparse
import json
import sys

from .checker import check_many, summarize, to_html, to_markdown
from .docflow import change_table, document_report, document_report_html, rewrite_document
from .docio import DocError, extract
from .preflight import validate_entry
from .formatter import cite, cite_many
from .importers import import_and_cite
from .mcp_server import serve_stdio
from .parser import parse_one
from .resolver import extract_inline_citations, resolve_sequence
from .rules import export_rules, load_profiles, load_rules

__all__ = ["main"]


def _read_json(path: str):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _read_lines(path: str) -> list[str]:
    with open(path, encoding="utf-8") as fh:
        return [line.strip() for line in fh if line.strip()]


def _cmd_types(args) -> int:
    rules, _ = load_rules(args.rules)
    width = max(len(name) for name in rules)
    for name in sorted(rules):
        rule = rules[name]
        print(f"{name.ljust(width)}  {rule['label']}")
    return 0


def _cmd_profiles(args) -> int:
    profiles = load_profiles(args.rules)
    if not profiles:
        print("当前未配置期刊方言。")
        return 0
    width = max(len(name) for name in profiles)
    for name in sorted(profiles):
        p = profiles[name]
        print(f"{name.ljust(width)}  {p.get('label', '')}")
    return 0


def _cmd_cite(args) -> int:
    if args.file:
        data = _read_json(args.file)
    elif args.data:
        data = json.loads(args.data)
    else:
        print("错误：需要 --data 或 --file", file=sys.stderr)
        return 2
    print(cite(args.type, data, args.rules, profile=args.profile))
    return 0


def _cmd_batch(args) -> int:
    items = _read_json(args.file)
    if isinstance(items, dict):
        items = items.get("items") or []
    for line in cite_many(items, args.rules, profile=args.profile):
        print(line)
    return 0


def _cmd_compare(args) -> int:
    """Compare the same ordered input under two named profiles."""
    items = _read_json(args.file)
    if isinstance(items, dict):
        items = items.get("items")
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        print("请提供条目数组或包含 items 数组的对象。", file=sys.stderr)
        return 2
    for i, item in enumerate(items, 1):
        try:
            validate_entry(item)
        except ValueError as exc:
            print(f"第 {i} 条有误，{exc}", file=sys.stderr)
            return 2
    source = args.profile or "handbook_2nd"
    profiles = load_profiles(args.rules)
    if source not in profiles or args.to not in profiles:
        print("未知体例，可选 " + ", ".join(sorted(profiles)), file=sys.stderr)
        return 2
    try:
        left = cite_many(items, args.rules, profile=source)
        right = cite_many(items, args.rules, profile=args.to)
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        print(f"输入条目错误 {error}", file=sys.stderr)
        return 2
    rows = [
        {"index": i, "before": a, "after": b, "changed": a != b}
        for i, (a, b) in enumerate(zip(left, right), 1)
    ]
    if args.json:
        print(json.dumps({"from": source, "to": args.to, "rows": rows}, ensure_ascii=False, indent=2))
    else:
        for row in rows:
            print(row["index"], "有变化" if row["changed"] else "一致", row["before"])
            if row["changed"]:
                print("  →", row["after"])
    return 0


def _cmd_show(args) -> int:
    rules, _ = load_rules(args.rules)
    if args.type not in rules:
        print(f"错误：未知类型 {args.type}", file=sys.stderr)
        return 2
    rule = rules[args.type]
    print(f"类型: {rule['type']}")
    print(f"名称: {rule['label']}")
    print(f"文件: {rule['_file']}")
    print(f"说明: {rule.get('description', '').strip()}")
    print(f"依据: {rule.get('source', '').strip()}")
    print("示例:")
    for example in rule.get("examples") or []:
        print(f"  {example}")
    return 0


def _cmd_export(args) -> int:
    path = export_rules(args.out, args.rules)
    print(f"已导出规则到 {path}")
    return 0


def _cmd_parse(args) -> int:
    """脚注文本 → 字段。用于人工核对与模型补字段前的预解析。"""
    if args.file:
        texts = _read_lines(args.file)
    elif args.text:
        texts = [args.text]
    else:
        print("错误：需要 --text 或 --file", file=sys.stderr)
        return 2

    payload = []
    for text in texts:
        result = parse_one(text)
        payload.append(
            {
                "text": result.get("original", text),
                "type": result.get("type"),
                "data": result.get("data") or {},
                "ok": result.ok,
                "reason": result.get("reason", ""),
            }
        )
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for item in payload:
            flag = item["type"] if item["ok"] else f"未解析（{item['reason']}）"
            print(f"{item['text']}\n  -> {flag}")
            if item["ok"]:
                print(f"     {json.dumps(item['data'], ensure_ascii=False)}")
    return 0


def _cmd_check(args) -> int:
    """核查脚注文本（按行读入）。"""
    if args.file:
        entries = [{"locator": f"第 {i} 行", "text": t} for i, t in enumerate(_read_lines(args.file), 1)]
    elif args.text:
        entries = [{"locator": "输入", "text": args.text}]
    else:
        print("错误：需要 --text 或 --file", file=sys.stderr)
        return 2

    results = check_many(entries, args.rules, profile=args.profile)
    if args.json:
        print(json.dumps({"summary": summarize(results), "results": results}, ensure_ascii=False, indent=2))
        return 0
    print(to_markdown(results))
    return 0


def _cmd_doc_extract(args) -> int:
    entries = extract(args.file)
    if args.json:
        print(json.dumps(entries, ensure_ascii=False, indent=2))
    else:
        print(f"共 {len(entries)} 条脚注：")
        for entry in entries:
            print(f"  {entry['locator']}: {entry['text']}")
    return 0


def _cmd_doc_check(args) -> int:
    if getattr(args, "format", "md") == "html":
        report = document_report_html(args.file, args.rules, profile=args.profile)
    else:
        report = document_report(args.file, args.rules, profile=args.profile)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(report)
        print(f"报告已写入 {args.out}")
    else:
        print(report)
    return 0


def _cmd_import(args) -> int:
    with open(args.file, encoding="utf-8") as fh:
        raw = fh.read()
    items = import_and_cite(
        raw,
        fmt=args.format,
        filename=args.file,
        rules_dir=args.rules,
        profile=args.profile,
    )
    if args.json:
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return 0
    for item in items:
        print(item["citation"])
    return 0


def _cmd_resolve(args) -> int:
    if args.file.lower().endswith((".docx", ".md", ".markdown")):
        lines = [e["text"] for e in extract(args.file)]
    else:
        lines = _read_lines(args.file)
    res = resolve_sequence(lines, rules_dir=args.rules, profile=args.profile)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    print(f"脚注总数 {res['total']}，首次引用 {res['first_count']}，可简写再次引用 {res['repeat_count']}，交叉引用异常 {len(res['issues'])}")
    for item in res["items"]:
        tag = {"first": "首引", "consecutive": "同上注", "repeat": "同前注", "short_ref": "简写", "unparsed": "未解析"}.get(item["kind"], item["kind"])
        print(f"  [{item['index']}] ({tag}) {item['short_form']}")
    for issue in res["issues"]:
        print(f"  [异常] {issue['message']}")
    return 1 if res["issues"] else 0


def _cmd_scan(args) -> int:
    with open(args.file, encoding="utf-8") as fh:
        text = fh.read()
    res = extract_inline_citations(text)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    print(f"共检出 {res['total']} 处法律引注（法条 {len(res['statutes'])} / 案号 {len(res['cases'])} / 指导性案例 {len(res['guiding_cases'])} / 案例库 {len(res['case_db_ids'])}）")
    for s in res["statutes"]:
        print(f"  [法条 第{s['line']}行] {s['raw']}")
    for c in res["cases"]:
        print(f"  [案号 第{c['line']}行] {c['case_number']}")
    for g in res["guiding_cases"]:
        print(f"  [指导案例 第{g['line']}行] {g['raw']}")
    for d in res["case_db_ids"]:
        print(f"  [案例库 第{d['line']}行] {d['database_number']}")
    return 0


def _cmd_mcp(args) -> int:
    return serve_stdio()


def _cmd_doc_rewrite(args) -> int:
    try:
        result = rewrite_document(args.file, args.out, args.rules, profile=args.profile)
    except DocError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2

    stats = result["summary"]
    print(
        f"脚注总数 {stats['total']}，完全合规 {stats['ok']}，"
        f"标点需规范化 {stats['style']}，格式不符 {stats['diff']}，"
        f"未能解析 {stats['unparsed']}"
    )
    if result["changed"]:
        print(f"已改写 {result['changed']} 条，输出到 {result['out_path']}")
        print(f"写回复核：{'通过' if result['verified'] else '未通过'}")
        for note in result.get("verify_notes", []):
            print(f"  - {note}")
        if args.table:
            with open(args.table, "w", encoding="utf-8") as fh:
                fh.write(change_table(result["changes"]))
            print(f"对照表已写入 {args.table}")
        else:
            print()
            print(change_table(result["changes"]))
    else:
        print(result.get("note", "没有需要改写的脚注。"))

    if result["skipped"]:
        print()
        print("以下脚注未改动：")
        for item in result["skipped"]:
            if item["status"] == "unparsed":
                print(f"  {item['locator']}（未能解析）：{item['text']}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="cn-legal-citation",
        description="按《法学引注手册》（第二版）生成、核查、改写中文法学脚注",
    )
    parser.add_argument("--rules", help="自定义规则目录，默认使用包内 rules/")
    parser.add_argument("--profile", help="期刊方言配置，如 handbook_2nd / chinese_fullwidth")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("types", help="列出所有文献类型").set_defaults(func=_cmd_types)
    compare = sub.add_parser("compare", help="批量对照两套期刊标点体例")
    compare.add_argument("--file", required=True)
    compare.add_argument("--to", required=True, help="目标体例")
    compare.add_argument("--json", action="store_true")
    compare.set_defaults(func=_cmd_compare)

    sub.add_parser("profiles", help="列出所有期刊方言配置").set_defaults(func=_cmd_profiles)

    cite_cmd = sub.add_parser("cite", help="生成单条脚注")
    cite_cmd.add_argument("--type", required=True, help="文献类型，如 book")
    cite_cmd.add_argument("--data", help="文献信息 JSON 字符串")
    cite_cmd.add_argument("--file", help="文献信息 JSON 文件路径")
    cite_cmd.set_defaults(func=_cmd_cite)

    batch_cmd = sub.add_parser("batch", help="批量生成脚注")
    batch_cmd.add_argument("--file", required=True, help="JSON 文件，含条目数组")
    batch_cmd.set_defaults(func=_cmd_batch)

    show_cmd = sub.add_parser("show", help="查看某类型的规则说明与示例")
    show_cmd.add_argument("--type", required=True)
    show_cmd.set_defaults(func=_cmd_show)

    export_cmd = sub.add_parser(
        "export", help="把规则导出为单个 JSON，供免安装环境使用"
    )
    export_cmd.add_argument("--out", required=True, help="输出路径，如 rules.json")
    export_cmd.set_defaults(func=_cmd_export)

    parse_cmd = sub.add_parser("parse", help="脚注文本 → 字段（逆向解析）")
    parse_cmd.add_argument("--text", help="单条脚注文本")
    parse_cmd.add_argument("--file", help="文本文件，每行一条脚注")
    parse_cmd.add_argument("--json", action="store_true", help="输出 JSON")
    parse_cmd.set_defaults(func=_cmd_parse)

    check_cmd = sub.add_parser("check", help="核查脚注文本是否合式样")
    check_cmd.add_argument("--text", help="单条脚注文本")
    check_cmd.add_argument("--file", help="文本文件，每行一条脚注")
    check_cmd.add_argument("--json", action="store_true", help="输出 JSON")
    check_cmd.set_defaults(func=_cmd_check)

    doc_extract = sub.add_parser("doc-extract", help="提取文档中的脚注")
    doc_extract.add_argument("--file", required=True, help=".md 或 .docx")
    doc_extract.add_argument("--json", action="store_true")
    doc_extract.set_defaults(func=_cmd_doc_extract)

    doc_check = sub.add_parser("doc-check", help="核查整篇文档的脚注")
    doc_check.add_argument("--file", required=True, help=".md 或 .docx")
    doc_check.add_argument("--format", choices=["md", "html"], default="md", help="报告输出格式（md 或离线 html）")
    doc_check.add_argument("--out", help="报告输出路径，缺省打印到屏幕")
    doc_check.set_defaults(func=_cmd_doc_check)

    doc_rewrite = sub.add_parser(
        "doc-rewrite", help="把文档中格式不符的脚注改写为规范式样（输出副本）"
    )
    doc_rewrite.add_argument("--file", required=True, help=".md 或 .docx")
    doc_rewrite.add_argument("--out", required=True, help="输出副本路径，不得与原件相同")
    doc_rewrite.add_argument("--table", help="改动对照表输出路径")
    doc_rewrite.set_defaults(func=_cmd_doc_rewrite)

    import_cmd = sub.add_parser("import", help="导入 BibTeX / CSL-JSON / RIS 题录并生成脚注")
    import_cmd.add_argument("--file", required=True, help=".bib / .json / .ris 题录文件")
    import_cmd.add_argument("--format", choices=["auto", "bibtex", "csl", "ris"], default="auto")
    import_cmd.add_argument("--json", action="store_true", help="输出结构化 JSON")
    import_cmd.set_defaults(func=_cmd_import)

    resolve_cmd = sub.add_parser("resolve", help="解析脚注序列的再次引用（同上注/同前注）并检测悬空引用")
    resolve_cmd.add_argument("--file", required=True, help="每行一条脚注的文本文件，或 .md / .docx")
    resolve_cmd.add_argument("--json", action="store_true", help="输出 JSON")
    resolve_cmd.set_defaults(func=_cmd_resolve)

    scan_cmd = sub.add_parser("scan", help="从中文法律正文中扫描抽取法条、案号与案例库编号")
    scan_cmd.add_argument("--file", required=True, help="待扫描文本或 Markdown 文件")
    scan_cmd.add_argument("--json", action="store_true", help="输出 JSON")
    scan_cmd.set_defaults(func=_cmd_scan)

    sub.add_parser("mcp", help="启动零依赖 MCP Server（JSON-RPC 2.0 over stdio）").set_defaults(func=_cmd_mcp)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
