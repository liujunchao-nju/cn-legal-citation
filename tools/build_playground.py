#!/usr/bin/env python3
"""构建零后端、零外链的离线互动演示页（docs/index.html），供 GitHub Pages 发布。"""

from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cn_legal_citation import __version__, load_profiles, load_rules  # noqa: E402


from cn_legal_citation.preflight import REQUIRED  # noqa: E402


def build() -> pathlib.Path:
    rules, default_punct = load_rules()
    profiles = load_profiles()
    catalog = [
        {
            "type": k,
            "label": v["label"],
            "source": v.get("source", ""),
            "examples": v.get("examples") or [],
        }
        for k, v in sorted(rules.items())
    ]
    payload = {
        "version": __version__,
        "defaultPunct": default_punct,
        "profiles": profiles,
        "required": REQUIRED,
        "catalog": catalog,
    }
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>cn-legal-citation v{__version__} · 《法学引注手册》（第二版）在线引注工坊</title>
<style>
:root {{
  --bg:#faf9f5; --surface:#ffffff; --ink:#14181f; --muted:#525c6a; --line:#e3dfd5;
  --brand:#8b1e24; --brand-soft:#f9ecec; --accent:#1d4ed8; --ok:#15803d;
}}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--ink);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",serif; line-height:1.65; }}
header {{ border-bottom:1px solid var(--line); background:var(--surface); padding:28px 20px; }}
.wrap {{ max-width:1080px; margin:0 auto; padding:0 16px; }}
.eyebrow {{ font-size:12px; letter-spacing:.08em; text-transform:uppercase; color:var(--brand); font-weight:700; font-family:sans-serif; }}
h1 {{ margin:6px 0 8px; font-size:28px; font-family:"PingFang SC","Microsoft YaHei",sans-serif; }}
.lead {{ margin:0; color:var(--muted); font-size:15px; font-family:sans-serif; max-width:760px; }}
.badges {{ display:flex; flex-wrap:wrap; gap:8px; margin-top:14px; font-family:sans-serif; }}
.badge {{ background:var(--brand-soft); color:var(--brand); padding:3px 10px; border-radius:999px; font-size:12px; font-weight:600; }}
.tabs {{ display:flex; gap:8px; margin:22px 0 16px; flex-wrap:wrap; font-family:sans-serif; }}
.tab {{ border:1px solid var(--line); background:var(--surface); padding:8px 16px; border-radius:8px; cursor:pointer; font-size:14px; font-weight:600; color:var(--muted); }}
.tab.active {{ background:var(--brand); color:#fff; border-color:var(--brand); }}
.panel {{ display:none; }}
.panel.active {{ display:block; }}
.grid {{ display:grid; grid-template-columns:1fr 1fr; gap:18px; align-items:start; }}
.card {{ background:var(--surface); border:1px solid var(--line); border-radius:12px; padding:20px; margin-bottom:16px; font-family:sans-serif; }}
label {{ display:block; font-size:13px; font-weight:600; color:var(--muted); margin:10px 0 4px; }}
input, select, textarea {{ width:100%; padding:9px 11px; border:1px solid #d4cfc4; border-radius:8px; font-size:14px; font-family:inherit; background:#fff; }}
textarea {{ min-height:140px; resize:vertical; }}
.result-box {{ background:#fdfcf9; border:1.5px solid var(--brand); border-radius:10px; padding:16px; font-size:16px; font-family:"Songti SC","SimSun",serif; min-height:68px; word-break:break-word; }}
.row {{ display:flex; gap:8px; flex-wrap:wrap; margin-top:12px; }}
.btn {{ border:1px solid var(--line); background:var(--surface); color:var(--ink); padding:8px 14px; border-radius:8px; cursor:pointer; font-size:13px; font-weight:600; }}
.btn.primary {{ background:var(--brand); color:#fff; border-color:var(--brand); }}
.pill {{ display:inline-block; background:#eef2ff; color:var(--accent); border-radius:6px; padding:2px 8px; margin:3px 6px 3px 0; font-size:13px; }}
table {{ width:100%; border-collapse:collapse; font-size:13px; }}
th, td {{ text-align:left; padding:9px 8px; border-bottom:1px solid var(--line); vertical-align:top; }}
th {{ color:var(--muted); font-weight:700; }}
footer {{ text-align:center; color:var(--muted); font-size:12px; padding:28px 16px; font-family:sans-serif; }}
@media (max-width:760px) {{ .grid {{ grid-template-columns:1fr; }} }}
main, .grid > *, .card, .panel, .wrap {{ min-width:0; }}
.card {{ overflow-wrap:anywhere; }}
button:focus-visible,a:focus-visible {{ outline:3px solid #b88630; outline-offset:3px; }}
.btn:disabled {{ opacity:.55; cursor:not-allowed; }}
.actions {{ display:flex; flex-wrap:wrap; gap:8px; margin:12px 0; align-items:center; }}
.review-note {{ background:#f4f6f3; border-left:3px solid var(--brand); padding:12px 14px; margin:12px 0; line-height:1.7; font-size:14px; }}
.review-note p {{ margin:4px 0; }}
.review-note button, .jump {{ font:inherit; color:var(--brand); border:0; background:none; cursor:pointer; text-decoration:underline; text-underline-offset:3px; padding:4px; }}
details > summary {{ cursor:pointer; color:var(--brand); font-weight:600; }}
.card mark {{ background:#ffe7a3; color:#302317; }}
.grid select, .grid input {{ max-width:100%; }}
@media(max-width:600px) {{
  .grid {{ display:block; }}
  .card {{ padding:14px; }}
  h1 {{ font-size:23px; }}
  .tabs {{ gap:5px; }}
  .tab {{ padding:9px; font-size:13px; }}
  .wrap {{ padding-inline:12px; }}
  .card pre {{ white-space:pre-wrap; overflow-wrap:anywhere; }}
  .card textarea {{ font-size:16px; }}
}}
input[aria-invalid="true"] {{border-color:#a42e21;background:#fff4ee}}
#validation {{margin:.8rem 0}}
</style>
</head>
<body>
<header>
  <div class="wrap">
    <div class="eyebrow">cn-legal-citation v{__version__} · 纯本地离线引擎演示</div>
    <h1>《法学引注手册》（第二版）在线引注工坊</h1>
    <p class="lead">同一条脚注，换到另一种标点体例会改哪些字？填入题录，对照两版后加入清单。网页支持 8 类常用题录，另可查阅全部 69 类规则。</p>
    <div class="badges">
      <span class="badge">69 类文献 / 150 条体例</span>
      <span class="badge">4 套期刊方言</span>
      <span class="badge">零数据上传 · 离线可用</span>
      <span class="badge">MIT Open Source</span>
    </div>
  </div>
</header>

<main class="wrap">
  <div style="font:14px/1.65 sans-serif;color:var(--muted)">本页在浏览器内处理，刷新后清空。请只使用虚构或脱敏内容。 <a style="color:var(--brand)" href="https://github.com/liujunchao-nju/cn-legal-citation">源码与使用说明</a></div>
  <div class="tabs">
    <button class="tab active" onclick="switchTab('gen', this)">交互式引注生成</button>
    <button class="tab" onclick="switchTab('scan', this)">正文法条与案号扫描</button>
    <button class="tab" onclick="switchTab('catalog', this)">69 类规则与示例库</button>
  </div>

  <section id="tab-gen" class="panel active">
    <div class="grid">
      <div class="card">
        <label for="docType">文献类型</label>
        <select id="docType" onchange="renderFields()">
          <option value="book">中文著作（book）</option>
          <option value="journal">中文期刊论文（journal）</option>
          <option value="newspaper">中文报纸文章（newspaper）</option>
          <option value="thesis">学位论文（thesis）</option>
          <option value="wechat">微信公众号文章（wechat）</option>
          <option value="legal">法律条文（legal）</option>
          <option value="case">裁判文书 / 案例库（case）</option>
          <option value="en_article">英文期刊论文（en_article）</option>
        </select>
        <label for="profile">目标期刊标点方言</label>
        <select id="profile" onchange="updateCitation()"></select>
        <div id="dynamicFields"></div>
        <div class="row">
          <button class="btn" onclick="fillPreset()">填入经典示例</button>
        </div>
      </div>
      <div class="card">
        <label>规范脚注实时输出</label>
        <div id="validation" role="status" class="review-note"></div>
        <div id="citationOut" class="result-box"></div>
        <label for="otherStyle">对照体例 · 仅预览标点差异</label>
        <select id="otherStyle" onchange="updateCitation()"></select>
        <div id="styleDiff" class="review-note" aria-live="polite"></div>
        <div class="actions"><button id="queue" class="btn">加入批次</button>
        <button id="downloadBatch" class="btn" disabled>导出 JSON</button>
        <button id="undo" class="btn" disabled>撤销末条</button></div>
        <ol id="batchRows" style="padding-left:22px;overflow-wrap:anywhere"></ol>
        <div id="batchCount" class="muted" role="status">批次为空。下载文件含录入字段，请妥善保管。</div>
        <div class="row">
          <button class="btn primary" onclick="copyCitation(this)">复制脚注</button>
          <button class="btn" onclick="copyCli(this)">复制 CLI 命令</button>
        </div>
        <label style="margin-top:18px;">对应 CLI 调用命令</label>
        <pre id="cliPreview" style="background:#f4f2ec;padding:12px;border-radius:8px;overflow-x:auto;font-size:12px;"></pre>
      </div>
    </div>
  </section>

  <section id="tab-scan" class="panel">
    <div class="card">
      <label for="scanInput">粘贴中文法律论文、起诉状或案例分析正文</label>
      <textarea id="scanInput">依据《民法典》第585条第2款及《公司法》第16条，参照最高人民法院指导性案例27号、人民法院案例库2024-18-2-053-001，以及上海市松江区人民法院（2025）沪0117刑初373号刑事判决书。</textarea>
      <div class="row"><button class="btn primary" onclick="runScan()">立即扫描抽取</button></div>
      <div id="scanResult" style="margin-top:16px;"></div>
    </div>
  </section>

  <section id="tab-catalog" class="panel">
    <div class="card">
      <label for="catSearch">搜索 69 类文献类型、条款依据或示例</label>
      <input id="catSearch" placeholder="输入关键词，如：日文、白皮书、指导性案例、公众号、en_case..." oninput="renderCatalog()">
      <div style="overflow-x:auto;margin-top:14px;">
        <table>
          <thead><tr><th>类型标识</th><th>名称</th><th>手册依据</th><th>代表示例</th></tr></thead>
          <tbody id="catBody"></tbody>
        </table>
      </div>
    </div>
  </section>
</main>

<footer>cn-legal-citation · 开源仓库 github.com/liujunchao-nju/cn-legal-citation · 本工具仅供学术研究与排版辅助，不构成法律意见。</footer>

<script>
const DATA = {data_json};
const byId = id => document.getElementById(id);
function make(tag, text, parent, cls = "") {{
  const el = document.createElement(tag);
  el.className = cls;
  el.textContent = text;
  parent.append(el);
  return el;
}}
function downloadText(name, content) {{
  const url = URL.createObjectURL(new Blob([content], {{type:"text/plain;charset=utf-8"}}));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}}
const FORM_DEFS = {{
  book: [
    ["authors", "作者（多位用逗号隔开）", "王名扬"],
    ["title", "书名", "美国行政法"],
    ["edition", "版次（可选，如 第5版）", ""],
    ["translator", "译者（可选）", ""],
    ["publisher", "出版社", "中国法制出版社"],
    ["year", "出版年", "1995"],
    ["pages", "页码（如 18 或 73-75）", "18"]
  ],
  journal: [
    ["authors", "作者", "季卫东"],
    ["title", "篇名", "法律程序的意义"],
    ["journal", "期刊名", "中国社会科学"],
    ["year", "年份", "1993"],
    ["issue", "期号", "1"],
    ["pages", "页码", "83"]
  ],
  newspaper: [
    ["authors", "作者", "何海波"],
    ["title", "篇名", "判决书上网"],
    ["newspaper", "报纸名", "法制日报"],
    ["year", "年", "2000"], ["month", "月", "5"], ["day", "日", "21"], ["page", "版次", "2"]
  ],
  thesis: [
    ["authors", "作者", "李松锋"],
    ["title", "篇名", "游走在上帝与凯撒之间"],
    ["school", "授予单位", "中国政法大学"],
    ["year", "年份", "2013"], ["degree", "学位（博士/硕士）", "博士"], ["pages", "页码", "30"]
  ],
  wechat: [
    ["authors", "作者", "刘松山"],
    ["title", "篇名", "失信惩戒立法的三大问题"],
    ["account", "公众号名称", "中国法律评论"],
    ["year", "年", "2019"], ["month", "月", "11"], ["day", "日", "19"]
  ],
  legal: [
    ["name", "法律名称", "民法典"],
    ["revision", "修订年份说明（可选，如 2023年修订）", ""],
    ["article", "条款式（如 第1224条第1款第2项）", "第1224条第1款第2项"]
  ],
  case: [
    ["case_name", "案件名称（可选）", "田永诉北京科技大学案"],
    ["court", "审判法院", "北京市海淀区人民法院"],
    ["case_number", "案号", "(1998)海行初字第142号"],
    ["document_type", "文书类型", "行政判决书"]
  ],
  en_article: [
    ["authors", "Author(s)", "Cass R. Sunstein"],
    ["title", "Article Title", "Interpreting Statutes in the Regulatory State"],
    ["journal", "Journal", "Harvard Law Review"],
    ["volume", "Volume", "103"], ["first_page", "First Page", "405"], ["year", "Year", "1989"]
  ]
}};

function initProfiles() {{
  const sel = document.getElementById("profile");
  const keys = Object.keys(DATA.profiles);
  sel.innerHTML = keys.map(k => `<option value="${{k}}">${{DATA.profiles[k].label || k}} (${{k}})</option>`).join("");
  if (keys.includes("handbook_2nd")) sel.value = "handbook_2nd";
}}

function switchTab(id, btn) {{
  document.querySelectorAll(".tab").forEach(b => b.classList.remove("active"));
  document.querySelectorAll(".panel").forEach(p => p.classList.remove("active"));
  btn.classList.add("active");
  document.getElementById("tab-" + id).classList.add("active");
}}

function renderFields() {{
  const t = document.getElementById("docType").value;
  const defs = FORM_DEFS[t] || [];
  document.getElementById("dynamicFields").innerHTML = defs.map(([k, lbl, v]) =>
    `<label for="f_${{k}}">${{lbl}}</label><input id="f_${{k}}" value="${{v}}" oninput="updateCitation()">`
  ).join("");
  updateCitation();
}}

function fillPreset() {{ renderFields(); }}

function val(k) {{ const el = document.getElementById("f_" + k); return el ? el.value.trim() : ""; }}

function renderEntry(profKey) {{
  const t = document.getElementById("docType").value;

  const p = Object.assign({{}}, DATA.defaultPunct, (DATA.profiles[profKey] || {{}}).punctuation || {{}});
  const c = p.colon || ":", m = p.comma || ",", d = p.period || "。";
  let out = "";
  const payload = {{}};
  (FORM_DEFS[t] || []).forEach(([k]) => {{
    const v = val(k);
    if (!v) return;
    payload[k] = k === "authors" ? v.split(/[,，、]/).map(s => s.trim()).filter(Boolean) : (["year","month","day"].includes(k) && /^\\d+$/.test(v) ? Number(v) : v);
  }});
  const authors = (payload.authors || []);
  const authStr = authors.length > 3 ? authors[0] + "等" : authors.join("、");
  if (t === "book") {{
    out = `${{authStr ? authStr + c : ""}}《${{val("title")}}》${{val("edition") ? "(" + val("edition") + ")" : ""}}`
      + `${{val("translator") ? m + val("translator") + "译" : ""}}`
      + `${{val("publisher") || val("year") ? m + val("publisher") + (val("year") ? val("year") + "年版" : "") : ""}}`
      + `${{val("pages") ? m + "第" + val("pages") + "页" : ""}}${{d}}`;
  }} else if (t === "journal") {{
    out = `${{authStr ? authStr + c : ""}}《${{val("title")}}》${{m}}载《${{val("journal")}}》${{val("year")}}年第${{val("issue")}}期`
      + `${{val("pages") ? m + "第" + val("pages") + "页" : ""}}${{d}}`;
  }} else if (t === "newspaper") {{
    out = `${{authStr ? authStr + c : ""}}《${{val("title")}}》${{m}}载《${{val("newspaper")}}》${{val("year")}}年${{val("month")}}月${{val("day")}}日`
      + `${{val("page") ? m + "第" + val("page") + "版" : ""}}${{d}}`;
  }} else if (t === "thesis") {{
    out = `${{authStr ? authStr + c : ""}}《${{val("title")}}》${{m}}${{val("school")}}${{val("year")}}年${{val("degree")}}学位论文`
      + `${{val("pages") ? m + "第" + val("pages") + "页" : ""}}${{d}}`;
  }} else if (t === "wechat") {{
    out = `${{authStr ? authStr + c : ""}}《${{val("title")}}》${{m}}载微信公众号“${{val("account")}}”${{val("year")}}年${{val("month")}}月${{val("day")}}日${{d}}`;
  }} else if (t === "legal") {{
    out = `《${{val("name")}}》${{val("revision") ? "(" + val("revision") + ")" : ""}}${{val("article")}}${{d}}`;
  }} else if (t === "case") {{
    out = `${{val("case_name") ? val("case_name") + m : ""}}${{val("court")}}${{val("case_number")}}${{val("document_type")}}${{d}}`;
  }} else if (t === "en_article") {{
    out = `${{authors.join(", ")}}, ${{val("title")}}, ${{val("volume")}} ${{val("journal")}} ${{val("first_page")}} (${{val("year")}}).`;
  }}
  return {{out, t, payload}};
}}

const batch = [];
function updateBatch() {{
  byId("batchCount").textContent = "已有 " + batch.length + " 条。导出文件包含录入字段，请妥善保管。";
  const rows = byId("batchRows");
  rows.replaceChildren();
  batch.forEach(({{type,data}},i) => {{
    const row = make("li", type+" · "+(data.title || data.name || data.case_number)+" · "+(data.year || data.article || data.court)+" ",rows);
    make("button","移除第 "+(i+1)+" 条",row,"btn").onclick=()=>{{batch.splice(i,1);updateBatch();}};
  }});
  byId("downloadBatch").disabled = byId("undo").disabled = !batch.length;
}}
byId("queue").onclick = () => {{
  const {{t, payload}} = renderEntry(byId("profile").value);
  batch.push({{type:t, data:payload}});
  updateBatch();
}};
byId("undo").onclick = () => {{batch.pop(); updateBatch();}};
byId("downloadBatch").onclick = () => downloadText("citations.json", JSON.stringify(batch, null, 2));

function updateCitation() {{
  const profKey = byId("profile").value;
  const {{out, t, payload}} = renderEntry(profKey);
  const next = renderEntry(byId("otherStyle").value).out;
  byId("citationOut").textContent = out;
  const missing=DATA.required[t].filter(key=>!payload[key] || !String(payload[key]).trim());
  const bad=new Set(missing);
  const labels=new Map(FORM_DEFS[t].map(([key,label])=>[key,label]));
  const messages=missing.map(key=>"补填"+labels.get(key));
  if (labels.has("year") && val("year") && !/^[1-9][0-9]{{3}}$/.test(val("year"))) {{
    bad.add("year");
    messages.push("年份需为四位公历年份");
  }}
  if(labels.has("day") && !bad.size){{
    const [y,m,d]=["year","month","day"].map(k=>Number(val(k)));
    const date=new Date(Date.UTC(y,m-1,d));
    if (!/^[0-9]{{1,2}}$/.test(val("day")) || !/^[0-9]{{1,2}}$/.test(val("month")) ||
        date.getUTCMonth()!==m-1 || date.getUTCDate()!==d) {{
      bad.add("day");bad.add("month");messages.push("请核对年月日");
    }}
  }}
  for(const key of labels.keys()) byId("f_"+key).setAttribute("aria-invalid",String(bad.has(key)));
  const panel=byId("validation");
  panel.replaceChildren();
  panel.textContent=bad.size ? messages.join("，")+"。" : "基本字段已填写，题录及引文出处仍需核实。";
  if(!bad.size && t==="book" && !payload.publisher) panel.textContent="未填写出版社，请核对版本信息。";
  if(bad.size)make("button","定位问题",panel,"btn").onclick=()=>byId("f_"+[...bad][0]).focus();
  byId("queue").disabled = Boolean(bad.size);
  document.querySelectorAll("button[onclick^=copy]").forEach(b=>b.disabled=Boolean(bad.size));
  if(bad.size) {{
    byId("citationOut").textContent="待补正，暂不生成脚注";
    byId("styleDiff").textContent="";
    byId("cliPreview").textContent="";
    return;
  }}
  const box = byId("styleDiff");
  box.replaceChildren();
  if (next === out) {{
    box.textContent = "两套体例在此条预览中相同。";
  }} else if (out.length === next.length) {{
    const prev = [...out];
    [...next].forEach((ch,i) => make(ch === prev[i] ? "span" : "mark", ch, box));
  }} else {{
    make("mark", next, box);
  }}
  document.getElementById("cliPreview").textContent =
    `python -m cn_legal_citation --profile ${{profKey}} cite --type ${{t}} --data '${{JSON.stringify(payload).replace(/'/g, "'\\\\''")}}'`;
}}

async function copyField(btn,id) {{
  const original = btn.textContent;
  try {{
    await navigator.clipboard.writeText(byId(id).textContent);
    btn.textContent = "已复制";
  }} catch {{
    btn.textContent = "请手动复制";
  }}
  setTimeout(() => btn.textContent = original, 1400);
}}
function copyCitation(btn) {{return copyField(btn,"citationOut");}}
function copyCli(btn) {{return copyField(btn,"cliPreview");}}

function runScan() {{
  const text = document.getElementById("scanInput").value;
  const statutes = [...new Set([...text.matchAll(/《([^》]{{2,40}})》\\s*第([零一二三四五六七八九十百千0-9]+条(?:之[一二三四五六七八九十]+)?(?:第[零一二三四五六七八九十0-9]+款)?(?:第[零一二三四五六七八九十0-9]+项)?)/g)].map(m => `《${{m[1]}}》第${{m[2]}}`))];
  const cases = [...new Set([...text.matchAll(/[（(]\\d{{4}}[）)][\\u4e00-\\u9fff0-9]{{1,12}}?(?:刑|民|行|执|赔|知|破|海|仲|再|监|复|申|终|初|特)[\\u4e00-\\u9fff]{{0,6}}?第?\\d+号/g)].map(m => m[0]))];
  const guiding = [...new Set([...text.matchAll(/(?:最高人民法院|最高人民检察院)?指导性?案例\\s*第?\\s*\\d+\\s*号/g)].map(m => m[0]))];
  const dbIds = [...new Set([...text.matchAll(/(?<!\\d)(\\d{{4}}-\\d{{2}}-\\d-\\d{{3}}-\\d{{3}})(?!\\d)/g)].map(m => m[1]))];
  const block = (title, arr) => `<div style="margin-bottom:12px;"><strong>${{title}} (${{arr.length}})</strong><div>${{arr.length ? arr.map(x => `<span class="pill">${{x.replace(/&/g,"&amp;").replace(/</g,"&lt;")}}</span>`).join("") : '<span style="color:#64748b">未检出</span>'}}</div></div>`;
  document.getElementById("scanResult").innerHTML = block("法律条文", statutes) + block("裁判文书案号", cases) + block("指导性案例", guiding) + block("人民法院案例库编号", dbIds);
}}

function renderCatalog() {{
  const q = (document.getElementById("catSearch").value || "").trim().toLowerCase();
  const rows = DATA.catalog.filter(item => !q || JSON.stringify(item).toLowerCase().includes(q));
  document.getElementById("catBody").innerHTML = rows.map(item =>
    `<tr><td><code>${{item.type}}</code></td><td>${{item.label}}</td><td>${{item.source}}</td><td>${{(item.examples[0] || "-").replace(/</g,"&lt;")}}</td></tr>`
  ).join("");
}}

initProfiles();
byId("otherStyle").innerHTML = byId("profile").innerHTML;
byId("otherStyle").value = "chinese_fullwidth";
renderFields();
runScan();
renderCatalog();
</script>
</body>
</html>
"""
    out = ROOT / "docs" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


if __name__ == "__main__":
    p = build()
    print(f"已生成 {p} ({p.stat().st_size / 1024:.1f} KB)")
