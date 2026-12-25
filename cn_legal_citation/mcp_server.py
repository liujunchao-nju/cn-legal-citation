"""零第三方依赖的 Model Context Protocol (MCP) Server（JSON-RPC 2.0 over stdio）。

启动方式：
    python -m cn_legal_citation mcp

兼容 Claude Desktop、Cursor、Windsurf、Codex、Antigravity 等任何标准 MCP 客户端。
支持：UTF-8 Windows stdio、紧凑 JSON（节省 LLM Token）、Resources、Prompts、
JSON-RPC Batch 请求与基础参数校验。
"""

from __future__ import annotations

import json
import sys
from typing import Any

from .checker import check_many, summarize
from .formatter import cite
from .importers import import_and_cite
from .parser import parse_one
from .resolver import extract_inline_citations, resolve_sequence
from .rules import available_profiles, available_types, load_rules

__all__ = ["TOOLS", "RESOURCES", "PROMPTS", "handle_request", "serve_stdio"]

PROTOCOL_VERSION = "2024-11-05"
SUPPORTED_VERSIONS = ("2025-03-26", "2024-11-05")

TOOLS: list[dict[str, Any]] = [
    {
        "name": "cite_format",
        "description": "按《法学引注手册》（第二版）将结构化文献数据确定性渲染为规范脚注，支持期刊方言 profile。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "type": {"type": "string", "description": "文献类型（69种），如 book / journal / case / legal / en_article"},
                "data": {"type": "object", "description": "文献字段字典"},
                "profile": {"type": "string", "description": "可选期刊方言，如 handbook_2nd / chinese_fullwidth / faxue_yanjiu / zhongguo_faxue"},
            },
            "required": ["type", "data"],
        },
    },
    {
        "name": "cite_parse",
        "description": "将中文或英文法学脚注文本逆向解析为文献类型与结构化字段。",
        "inputSchema": {
            "type": "object",
            "properties": {"text": {"type": "string", "description": "原始脚注文本"}},
            "required": ["text"],
        },
    },
    {
        "name": "cite_check",
        "description": "批量核查脚注合规性（支持分号分隔的复合脚注），返回状态分级、差异点与规范改写文本。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "footnotes": {"type": "array", "items": {"type": "string"}, "description": "待核查脚注文本列表"},
                "profile": {"type": "string", "description": "可选期刊方言"},
            },
            "required": ["footnotes"],
        },
    },
    {
        "name": "cite_import",
        "description": "导入 BibTeX、CSL-JSON（Zotero 导出）或 RIS（知网导出）题录，直接转换为《法学引注手册》（第二版）脚注。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "content": {"type": "string", "description": "BibTeX / CSL-JSON / RIS 文本内容"},
                "format": {"type": "string", "enum": ["auto", "bibtex", "csl", "ris"], "default": "auto"},
                "profile": {"type": "string", "description": "可选期刊方言"},
            },
            "required": ["content"],
        },
    },
    {
        "name": "cite_resolve_sequence",
        "description": "解析整篇论文脚注序列中的首次引用与再次引用，生成「同上注 / 同前注〔N〕」简写并检测悬空交叉引用。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "footnotes": {"type": "array", "items": {"type": "string"}, "description": "按顺排列的脚注列表"},
                "profile": {"type": "string", "description": "可选期刊方言"},
            },
            "required": ["footnotes"],
        },
    },
    {
        "name": "cite_scan_text",
        "description": "从中文法律正文中扫描抽取全部法律条文、裁判文书案号、指导性案例与人民法院案例库编号。",
        "inputSchema": {
            "type": "object",
            "properties": {"text": {"type": "string", "description": "待扫描正文"}},
            "required": ["text"],
        },
    },
    {
        "name": "cite_list_types",
        "description": "列出全部支持的 69 种文献类型与可用期刊方言配置。",
        "inputSchema": {"type": "object", "properties": {}},
    },
]

RESOURCES: list[dict[str, Any]] = [
    {"uri": "citation://types", "name": "69类文献类型列表", "mimeType": "application/json"},
    {"uri": "citation://profiles", "name": "期刊方言配置列表", "mimeType": "application/json"},
    {"uri": "citation://rules", "name": "完整规则 JSON（零依赖）", "mimeType": "application/json"},
]

PROMPTS: list[dict[str, Any]] = [
    {
        "name": "audit_footnotes",
        "description": "按《法学引注手册》（第二版）批量核查并改写论文脚注",
        "arguments": [{"name": "profile", "description": "期刊方言（可选）", "required": False}],
    }
]


def _dump(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def _validate_required(tool_name: str, args: dict[str, Any]) -> None:
    if not isinstance(args, dict):
        raise ValueError("arguments must be an object")
    schema = next((t["inputSchema"] for t in TOOLS if t["name"] == tool_name), None)
    if schema:
        missing = [k for k in schema.get("required") or [] if k not in args]
        if missing:
            raise ValueError(f"Missing required argument(s) for {tool_name}: {', '.join(missing)}")


def _call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    _validate_required(name, args)
    if name == "cite_format":
        out = cite(args["type"], args["data"], profile=args.get("profile"))
        return {"citation": out}
    if name == "cite_parse":
        res = parse_one(args["text"])
        return {
            "ok": res.ok,
            "type": res.get("type"),
            "data": res.get("data") or {},
            "reason": res.get("reason", ""),
        }
    if name == "cite_check":
        results = check_many(args["footnotes"], profile=args.get("profile"))
        return {"summary": summarize(results), "results": results}
    if name == "cite_import":
        items = import_and_cite(
            args["content"],
            fmt=args.get("format", "auto"),
            profile=args.get("profile"),
        )
        return {"count": len(items), "items": items}
    if name == "cite_resolve_sequence":
        return resolve_sequence(args["footnotes"], profile=args.get("profile"))
    if name == "cite_scan_text":
        return extract_inline_citations(args["text"])
    if name == "cite_list_types":
        return {"types": available_types(), "profiles": available_profiles()}
    raise KeyError(f"Unknown tool: {name}")


def _read_resource(uri: str) -> dict[str, Any]:
    if uri == "citation://types":
        return {"types": available_types()}
    if uri == "citation://profiles":
        return {"profiles": available_profiles()}
    if uri == "citation://rules":
        rules, punctuation = load_rules()
        return {"punctuation": punctuation, "count": len(rules), "rules": rules}
    raise KeyError(f"Unknown resource URI: {uri}")


def handle_request(req: dict[str, Any] | list[dict[str, Any]]) -> dict[str, Any] | list[dict[str, Any]] | None:
    """处理单条或批量 JSON-RPC 2.0 请求，通知消息返回 None。"""
    if isinstance(req, list):
        replies = [r for item in req if (r := handle_request(item)) is not None]
        return replies or None

    method = req.get("method", "")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None
    if method == "initialize":
        client_ver = params.get("protocolVersion")
        ver = client_ver if client_ver in SUPPORTED_VERSIONS else PROTOCOL_VERSION
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": ver,
                "capabilities": {"tools": {}, "resources": {}, "prompts": {}},
                "serverInfo": {"name": "cn-legal-citation", "version": "0.4.0"},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": RESOURCES}}
    if method == "resources/read":
        uri = params.get("uri", "")
        try:
            data = _read_resource(uri)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"contents": [{"uri": uri, "mimeType": "application/json", "text": _dump(data)}]},
            }
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32002, "message": str(exc)}}
    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": PROMPTS}}
    if method == "prompts/get":
        name = params.get("name", "")
        args = params.get("arguments") or {}
        if name != "audit_footnotes":
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": f"Unknown prompt: {name}"}}
        prof = args.get("profile") or "handbook_2nd"
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "description": "按《法学引注手册》（第二版）批量核查并改写脚注",
                "messages": [
                    {
                        "role": "user",
                        "content": {
                            "type": "text",
                            "text": f"请调用 cite_check 与 cite_resolve_sequence（profile={prof}）核查以下脚注，标注差异并给出规范改写。",
                        },
                    }
                ],
            },
        }
    if method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments") or {}
        try:
            payload = _call_tool(tool_name, arguments)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": _dump(payload)}],
                    "isError": False,
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Error: {exc}"}],
                    "isError": True,
                },
            }
    if req_id is None:
        return None
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def _ensure_utf8_stdio() -> None:
    """在 Windows GBK 等默认编码环境下强制 stdio 使用 UTF-8，避免中文乱码或崩溃。"""
    for stream in (sys.stdin, sys.stdout):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:
                pass


def serve_stdio() -> int:
    """运行标准输入输出 MCP Server（按行 JSON-RPC 2.0）。"""
    _ensure_utf8_stdio()
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            sys.stdout.write(_dump(resp) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(_dump(resp) + "\n")
            sys.stdout.flush()
    return 0
