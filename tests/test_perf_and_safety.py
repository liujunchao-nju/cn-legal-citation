"""性能、零依赖、容错与 MCP 协议增强回归测试。"""

from __future__ import annotations

import json
import time

from cn_legal_citation import cite, clear_cache
from cn_legal_citation.checker import check_many
from cn_legal_citation.mcp_server import handle_request
from cn_legal_citation.normalize import date_cn
from cn_legal_citation.rules import JSON_RULES, RULES_DIR, _load_from_json, _load_from_yaml


def test_rules_json_matches_yaml_sources():
    y_rules, y_punct = _load_from_yaml(RULES_DIR)
    j_rules, j_punct, _ = _load_from_json(JSON_RULES)
    assert set(y_rules) == set(j_rules)
    assert y_punct == j_punct
    for key in y_rules:
        yv = {k: v for k, v in y_rules[key].items() if k != "_file"}
        jv = {k: v for k, v in j_rules[key].items() if k != "_file"}
        assert yv == jv, f"rules.json 与 YAML 存在漂移: {key}"


def test_bundled_json_cache_check_many_100_is_fast():
    clear_cache()
    samples = [
        "王泽鉴：《民法思维》，北京大学出版社2009年版，第15页。",
        "张明楷：《刑法学》（第6版），法律出版社2021年版，第120页。",
        "梁慧星：《民法解释学》，法律出版社2015年版，第42页。",
        "《中华人民共和国民法典》第577条。",
        "参见王利明：《合同法研究》，中国人民大学出版社2015年版，第200页。",
    ] * 20
    check_many(samples[:5])  # 预热
    t0 = time.perf_counter()
    res = check_many(samples)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert len(res) == 100
    assert elapsed_ms < 100, f"check_many(100) 耗时异常: {elapsed_ms:.1f}ms"


def test_date_cn_and_all_69_rules_no_crash():
    assert date_cn(2026, "05", "09") == "2026年5月9日"
    assert date_cn(2026, "X_month", "X_day") == "2026年X_month月X_day日"

    rules, _, _ = _load_from_json(JSON_RULES)
    for rtype, rule in sorted(rules.items()):
        sample = {}
        for fn, fspec in (rule.get("fields") or {}).items():
            ft = fspec.get("type", "plain")
            if ft == "author_list":
                sample[fn] = ["Alice", "Bob"]
            elif ft == "tail_period":
                sample[fn] = True
            else:
                sample[fn] = f"X_{fn}"
        out = cite(rtype, sample)
        assert isinstance(out, str)


def test_mcp_resources_prompts_batch_and_compact_json():
    init = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}})
    assert init["result"]["protocolVersion"] == "2025-03-26"
    assert "resources" in init["result"]["capabilities"]
    assert "prompts" in init["result"]["capabilities"]

    res_list = handle_request({"jsonrpc": "2.0", "id": 2, "method": "resources/list"})
    uris = {r["uri"] for r in res_list["result"]["resources"]}
    assert "citation://rules" in uris

    res_read = handle_request({"jsonrpc": "2.0", "id": 3, "method": "resources/read", "params": {"uri": "citation://types"}})
    raw = res_read["result"]["contents"][0]["text"]
    assert "\n  " not in raw, "应返回紧凑 JSON 以节省 Token"
    assert len(json.loads(raw)["types"]) == 69

    bad = handle_request({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "cite_format", "arguments": {}}})
    assert bad["result"]["isError"] is True

    batch = handle_request([
        {"jsonrpc": "2.0", "id": 5, "method": "ping"},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 6, "method": "prompts/list"},
    ])
    assert isinstance(batch, list) and len(batch) == 2
