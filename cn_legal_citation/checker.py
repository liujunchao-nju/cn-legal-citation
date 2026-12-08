"""脚注核查：解析 → 重新渲染 → 与原文字比对。

这是确定性的核心用法之一：如果一条脚注能被引擎的字段重新渲染出完全
相同的文本，说明它符合手册式样；渲染不出来，差异就是问题所在。

比对分三档：

- ``ok``：逐字一致。
- ``style``：字段与式样都对，只是标点用了全角或句末标点不同。手册印刷示例
  用半角冒号与逗号，因此这类可以自动规范化，单列一档避免噪音又不漏掉。
- ``diff``：结构不一致，给出原文与引擎渲染结果，并列出差异点。
- ``unparsed``：模式没认出，需要人工或模型补字段。
"""

from __future__ import annotations

import difflib
import html
import re

from .formatter import cite
from .parser import normalize, parse_one

__all__ = ["check_one", "check_many", "summarize", "to_markdown", "to_html"]

# 可自动改写的状态
FIXABLE = ("style", "diff")
_COMPOUND_SPLIT_RE = re.compile(r"[；;](?!\S*=)")


def _compare(original: str, rendered: str) -> str:
    if original == rendered:
        return "ok"
    if normalize(original) == normalize(rendered):
        return "style"
    return "diff"


def _split_compound(text: str) -> list[str]:
    """按中英文分号拆分潜在的复合脚注（避开 URL 参数中的分号）。"""
    parts = [p.strip() for p in _COMPOUND_SPLIT_RE.split(text.strip()) if p.strip()]
    return parts if len(parts) >= 2 else []


def _join_compound_rendered(parts: list[str]) -> str:
    """将多条子引注的渲染结果用中文分号拼合为一条完整复合脚注。"""
    cleaned: list[str] = []
    for idx, item in enumerate(parts):
        s = item.strip()
        if idx < len(parts) - 1 and s.endswith(("。", ".")):
            s = s[:-1]
        cleaned.append(s)
    return "；".join(cleaned)


def _check_single(text: str, rules_dir=None, profile: str | None = None) -> dict:
    parsed = parse_one(text)
    result = {
        "text": text.strip(),
        "type": parsed.get("type"),
        "data": parsed.get("data") or {},
    }
    if not parsed.ok:
        result.update(
            status="unparsed",
            reason=parsed.get("reason", ""),
            rendered="",
            details=[],
        )
        return result

    try:
        rendered = cite(parsed["type"], parsed["data"], rules_dir, profile=profile)
    except Exception as exc:  # 字段缺失或类型未知
        result.update(
            status="error",
            reason=f"渲染失败: {exc}",
            rendered="",
            details=[],
        )
        return result

    status = _compare(result["text"], rendered)
    result.update(
        status=status,
        rendered=rendered,
        details=_diff_detail(result["text"], rendered) if status != "ok" else [],
    )
    return result


def _diff_detail(original: str, rendered: str) -> list[str]:
    """给出人类可读的差异点。"""
    if original == rendered:
        return []
    if normalize(original) == normalize(rendered):
        return ["仅标点全角/半角不同，手册示例用半角"]
    matcher = difflib.SequenceMatcher(None, original, rendered)
    details = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        if tag == "replace":
            details.append(f"「{original[i1:i2]}」应为「{rendered[j1:j2]}」")
        elif tag == "delete":
            details.append(f"多余「{original[i1:i2]}」")
        elif tag == "insert":
            details.append(f"缺少「{rendered[j1:j2]}」")
    return details


def check_one(text: str, rules_dir=None, profile: str | None = None) -> dict:
    """核查单条脚注（支持复合脚注分句拆解）。"""
    single = _check_single(text, rules_dir, profile=profile)
    if single["status"] in ("ok", "style"):
        return single

    parts = _split_compound(text)
    if not parts:
        return single

    sub_results = [_check_single(part, rules_dir, profile=profile) for part in parts]
    # 仅当复合拆分后至少一条成功解析且原本无法解析，或全部子句均可解析时启用复合模式
    parsed_count = sum(1 for r in sub_results if r["status"] in ("ok", "style", "diff"))
    if parsed_count == 0 or (single["status"] != "unparsed" and parsed_count < len(sub_results)):
        return single

    if all(r.get("rendered") for r in sub_results):
        rendered = _join_compound_rendered([r["rendered"] for r in sub_results])
        status = _compare(text.strip(), rendered)
        details = _diff_detail(text.strip(), rendered) if status != "ok" else []
    else:
        rendered = ""
        status = "unparsed"
        details = [
            f"第 {idx} 句未解析：{r['text']}"
            for idx, r in enumerate(sub_results, 1)
            if r["status"] == "unparsed"
        ]

    return {
        "text": text.strip(),
        "type": "compound",
        "data": {"parts": len(sub_results)},
        "status": status,
        "rendered": rendered,
        "details": details,
        "sub_results": sub_results,
    }


def check_many(entries, rules_dir=None, profile: str | None = None) -> list[dict]:
    """核查一批脚注。

    ``entries`` 可以是字符串列表，也可以是形如
    ``{"locator": "脚注 3", "text": "..."}`` 的字典列表。
    """
    results = []
    for index, item in enumerate(entries, start=1):
        if isinstance(item, dict):
            locator = item.get("locator") or f"第 {index} 条"
            text = item.get("text", "")
        else:
            locator = f"第 {index} 条"
            text = item
        record = check_one(text, rules_dir, profile=profile)
        record["locator"] = locator
        results.append(record)
    return results


def summarize(results: list[dict]) -> dict:
    """汇总核查结果。"""
    counter = {"ok": 0, "style": 0, "diff": 0, "unparsed": 0, "error": 0}
    for item in results:
        counter[item["status"]] = counter.get(item["status"], 0) + 1
    total = len(results)
    return {
        "total": total,
        "ok": counter["ok"],
        "style": counter["style"],
        "diff": counter["diff"],
        "unparsed": counter["unparsed"],
        "error": counter["error"],
        "pass_rate": round(counter["ok"] / total * 100, 1) if total else 0.0,
        "fixable": counter["style"] + counter["diff"],
    }


def to_markdown(results: list[dict]) -> str:
    """把核查结果渲染成 Markdown 报告。"""
    stats = summarize(results)
    lines = [
        "# 脚注核查报告",
        "",
        f"- 脚注总数：{stats['total']}",
        f"- 完全合规：{stats['ok']}",
        f"- 标点需规范化：{stats['style']}",
        f"- 格式不符：{stats['diff']}",
        f"- 未能解析：{stats['unparsed']}",
        f"- 渲染出错：{stats['error']}",
        f"- 合规率：{stats['pass_rate']}%",
        f"- 可自动改写：{stats['fixable']}",
        "",
    ]
    problems = [r for r in results if r["status"] != "ok"]
    if not problems:
        lines.append("全部脚注均能用引擎逐字复现，未发现问题。")
        return "\n".join(lines)

    lines.append("## 问题清单")
    lines.append("")
    for item in problems:
        lines.append(f"### {item['locator']}")
        lines.append("")
        lines.append(f"- 原文：{item['text']}")
        if item["status"] == "unparsed":
            lines.append(f"- 状态：未能解析（{item.get('reason', '')}）")
        elif item["status"] == "error":
            lines.append(f"- 状态：{item.get('reason', '')}")
        else:
            label = "标点需规范化" if item["status"] == "style" else "格式不符"
            lines.append(f"- 状态：{label}（识别为 {item['type']}）")
            lines.append(f"- 建议改为：{item['rendered']}")
            for detail in item.get("details", []):
                lines.append(f"  - {detail}")
        lines.append("")
    return "\n".join(lines)


def to_html(results: list[dict], title: str = "法学脚注核查报告") -> str:
    """生成零外部依赖、可离线打开的交互式 HTML 核查报告。"""
    stats = summarize(results)
    status_meta = {
        "ok": ("完全合规", "ok"),
        "style": ("标点需规范化", "style"),
        "diff": ("格式不符", "diff"),
        "unparsed": ("未能解析", "unparsed"),
        "error": ("渲染出错", "diff"),
    }
    rows_html: list[str] = []
    for item in results:
        st = item.get("status", "unparsed")
        label, cls = status_meta.get(st, ("未知", "unparsed"))
        loc = html.escape(str(item.get("locator", "")))
        orig = html.escape(str(item.get("text", "")))
        rend = html.escape(str(item.get("rendered", "")))
        ctype = html.escape(str(item.get("type") or "-"))
        details = "".join(
            f"<li>{html.escape(str(d))}</li>" for d in (item.get("details") or [])
        )
        reason = html.escape(str(item.get("reason") or ""))
        suggestion_block = ""
        if rend and st in ("style", "diff"):
            suggestion_block = (
                f'<div class="suggest"><span class="tag-label">建议改为</span>'
                f'<code class="fixed-text">{rend}</code>'
                f'<button type="button" class="copy-btn" onclick="copyText(this)">复制</button></div>'
            )
        detail_block = f"<ul class='details'>{details}</ul>" if details else (
            f"<div class='reason'>{reason}</div>" if reason else ""
        )
        rows_html.append(
            f'<article class="card" data-status="{cls}">'
            f'<header class="card-head"><strong>{loc}</strong>'
            f'<span class="meta">类型: {ctype}</span>'
            f'<span class="badge badge-{cls}">{label}</span></header>'
            f'<div class="orig"><span class="tag-label">原文</span><span>{orig}</span></div>'
            f"{suggestion_block}{detail_block}</article>"
        )

    cards_joined = "\n".join(rows_html) or '<p class="empty">文档中未检出脚注。</p>'
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
:root {{ --bg:#f8fafc; --card:#ffffff; --ink:#0f172a; --muted:#475569; --line:#e2e8f0;
  --ok:#15803d; --ok-bg:#dcfce7; --style:#b45309; --style-bg:#fef3c7;
  --diff:#b91c1c; --diff-bg:#fee2e2; --unparsed:#334155; --unparsed-bg:#e2e8f0; --accent:#1d4ed8; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; padding:28px 16px; background:var(--bg); color:var(--ink);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif; line-height:1.6; }}
.wrap {{ max-width:960px; margin:0 auto; }}
h1 {{ margin:0 0 6px; font-size:24px; }}
.sub {{ color:var(--muted); margin:0 0 20px; font-size:14px; }}
.kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(130px,1fr)); gap:12px; margin-bottom:20px; }}
.kpi {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:14px; }}
.kpi .num {{ font-size:24px; font-weight:700; }}
.kpi .lbl {{ font-size:12px; color:var(--muted); }}
.filters {{ display:flex; flex-wrap:wrap; gap:8px; margin-bottom:16px; }}
.fbtn {{ border:1px solid var(--line); background:var(--card); color:var(--ink); border-radius:999px;
  padding:6px 14px; cursor:pointer; font-size:13px; }}
.fbtn.active {{ background:var(--accent); color:#fff; border-color:var(--accent); }}
.card {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:16px; margin-bottom:12px; }}
.card-head {{ display:flex; align-items:center; gap:10px; margin-bottom:10px; flex-wrap:wrap; }}
.meta {{ color:var(--muted); font-size:12px; margin-right:auto; }}
.badge {{ padding:2px 10px; border-radius:999px; font-size:12px; font-weight:600; }}
.badge-ok {{ background:var(--ok-bg); color:var(--ok); }}
.badge-style {{ background:var(--style-bg); color:var(--style); }}
.badge-diff {{ background:var(--diff-bg); color:var(--diff); }}
.badge-unparsed {{ background:var(--unparsed-bg); color:var(--unparsed); }}
.orig, .suggest {{ margin:6px 0; display:flex; align-items:flex-start; gap:8px; flex-wrap:wrap; }}
.tag-label {{ font-size:12px; color:var(--muted); min-width:56px; font-weight:600; }}
.fixed-text {{ background:#f1f5f9; padding:4px 8px; border-radius:6px; font-family:inherit; flex:1; }}
.copy-btn {{ border:1px solid var(--line); background:#fff; border-radius:6px; padding:4px 10px; cursor:pointer; font-size:12px; }}
.details {{ margin:8px 0 0 64px; padding-left:18px; color:var(--muted); font-size:13px; }}
.reason {{ margin:6px 0 0 64px; color:var(--muted); font-size:13px; }}
.hidden {{ display:none; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>{html.escape(title)}</h1>
  <p class="sub">依据《法学引注手册》（第二版）确定性引擎生成，离线自包含报告。</p>
  <section class="kpis">
    <div class="kpi"><div class="num">{stats['total']}</div><div class="lbl">脚注总数</div></div>
    <div class="kpi"><div class="num" style="color:var(--ok)">{stats['ok']}</div><div class="lbl">完全合规</div></div>
    <div class="kpi"><div class="num" style="color:var(--style)">{stats['style']}</div><div class="lbl">标点需规范化</div></div>
    <div class="kpi"><div class="num" style="color:var(--diff)">{stats['diff']}</div><div class="lbl">格式不符</div></div>
    <div class="kpi"><div class="num">{stats['unparsed']}</div><div class="lbl">未能解析</div></div>
    <div class="kpi"><div class="num" style="color:var(--accent)">{stats['pass_rate']}%</div><div class="lbl">合规率</div></div>
  </section>
  <div class="filters">
    <button class="fbtn active" onclick="filterCards('all', this)">全部 ({stats['total']})</button>
    <button class="fbtn" onclick="filterCards('ok', this)">完全合规 ({stats['ok']})</button>
    <button class="fbtn" onclick="filterCards('style', this)">标点需规范化 ({stats['style']})</button>
    <button class="fbtn" onclick="filterCards('diff', this)">格式不符 ({stats['diff']})</button>
    <button class="fbtn" onclick="filterCards('unparsed', this)">未能解析 ({stats['unparsed']})</button>
  </div>
  <main id="list">{cards_joined}</main>
</div>
<script>
function filterCards(status, btn) {{
  document.querySelectorAll('.fbtn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  document.querySelectorAll('.card').forEach(c => {{
    c.classList.toggle('hidden', status !== 'all' && c.dataset.status !== status);
  }});
}}
function copyText(btn) {{
  const text = btn.previousElementSibling.textContent;
  if (navigator.clipboard) {{
    navigator.clipboard.writeText(text).then(() => {{ btn.textContent = '已复制'; setTimeout(() => btn.textContent = '复制', 1200); }});
  }}
}}
</script>
</body>
</html>
"""
