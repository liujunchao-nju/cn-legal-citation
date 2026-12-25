"""引注规则加载。

规则与代码分离：所有式样定义在 rules/*.yaml 中，本模块只负责读取与校验。
新增一种文献类型不需要改代码，新增一个 YAML 文件即可。

为便于把引擎内嵌进技能包等免安装场景运行，本模块支持在缺少 PyYAML 时
回退读取 rules.json（由 ``cn-legal-citation export`` 生成）。
"""

from __future__ import annotations

import json
import pathlib

try:  # PyYAML 为可选依赖：缺失时回退 JSON 规则
    import yaml
    _YAML_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
except ImportError:  # pragma: no cover - 取决于运行环境
    yaml = None
    _YAML_LOADER = None

PACKAGE_DIR = pathlib.Path(__file__).resolve().parent
RULES_DIR = PACKAGE_DIR / "rules"
JSON_RULES = PACKAGE_DIR / "rules.json"

DEFAULT_PUNCTUATION = {
    "colon": ":",
    "comma": ",",
    "period": "。",
}

REQUIRED_RULE_KEYS = ("type", "label", "segments")

# 进程内规则缓存：
# - 默认内置 rules.json：进程内一次加载后零 stat() 直取（提速 ~30x，且零第三方依赖）
# - 显式传入自定义 rules_dir 时：按目录指纹热感知变更
_YAML_RULES_CACHE: dict[tuple, tuple[dict[str, dict], dict, dict[str, dict]]] = {}
_JSON_RULES_CACHE: dict[tuple, tuple[dict[str, dict], dict, dict[str, dict]]] = {}
_BUNDLED_JSON_CACHE: tuple[dict[str, dict], dict, dict[str, dict]] | None = None


def clear_cache() -> None:
    """清空规则与方言内存缓存（测试或热更新规则文件后调用）。"""
    global _BUNDLED_JSON_CACHE
    _BUNDLED_JSON_CACHE = None
    _YAML_RULES_CACHE.clear()
    _JSON_RULES_CACHE.clear()


def _yaml_load(stream):
    return yaml.load(stream, Loader=_YAML_LOADER)


def _dir_fingerprint(directory: pathlib.Path) -> tuple[tuple[str, int], ...]:
    items: list[tuple[str, int]] = []
    for path in sorted(directory.glob("*.yaml")):
        try:
            items.append((path.name, path.stat().st_mtime_ns))
        except OSError:
            continue
    profiles_dir = directory / "profiles"
    if profiles_dir.is_dir():
        for path in sorted(profiles_dir.glob("*.yaml")):
            try:
                items.append((f"profiles/{path.name}", path.stat().st_mtime_ns))
            except OSError:
                continue
    return tuple(items)


class RuleError(ValueError):
    """规则文件不合法。"""


def _validate(doc: dict, source: str) -> dict:
    if not isinstance(doc, dict):
        raise RuleError(f"{source} 内容必须是映射")
    missing = [k for k in REQUIRED_RULE_KEYS if k not in doc]
    if missing:
        raise RuleError(f"{source} 缺少必要字段: {', '.join(missing)}")
    if not isinstance(doc["segments"], list) or not doc["segments"]:
        raise RuleError(f"{source} 的 segments 必须是非空列表")
    return doc


def _load_from_yaml(directory: pathlib.Path):
    rules: dict[str, dict] = {}
    punctuation = dict(DEFAULT_PUNCTUATION)
    for path in sorted(directory.glob("*.yaml")):
        with path.open(encoding="utf-8") as fh:
            doc = _yaml_load(fh)
        if not isinstance(doc, dict):
            raise RuleError(f"{path.name} 内容必须是映射")
        if path.stem == "index":
            punctuation.update(doc.get("punctuation") or {})
            continue
        _validate(doc, path.name)
        doc["_file"] = path.name
        rules[doc["type"]] = doc
    return rules, punctuation


def _load_profiles_from_yaml(directory: pathlib.Path) -> dict[str, dict]:
    profiles_dir = directory / "profiles"
    profiles: dict[str, dict] = {}
    if not profiles_dir.is_dir():
        return profiles
    for path in sorted(profiles_dir.glob("*.yaml")):
        with path.open(encoding="utf-8") as fh:
            doc = _yaml_load(fh)
        if not isinstance(doc, dict):
            continue
        name = str(doc.get("name") or path.stem)
        profiles[name] = doc
    return profiles


def _load_yaml_bundle(directory: pathlib.Path):
    resolved = directory.resolve()
    fp = _dir_fingerprint(resolved)
    key = (str(resolved), fp)
    cached = _YAML_RULES_CACHE.get(key)
    if cached is not None:
        return cached
    rules, punctuation = _load_from_yaml(resolved)
    profiles = _load_profiles_from_yaml(resolved)
    bundle = (rules, punctuation, profiles)
    _YAML_RULES_CACHE[key] = bundle
    return bundle


def _load_from_json(path: pathlib.Path):
    resolved = path.resolve()
    try:
        mtime = resolved.stat().st_mtime_ns
    except OSError:
        mtime = 0
    key = (str(resolved), mtime)
    cached = _JSON_RULES_CACHE.get(key)
    if cached is not None:
        return cached
    with resolved.open(encoding="utf-8") as fh:
        payload = json.load(fh)
    punctuation = dict(DEFAULT_PUNCTUATION)
    punctuation.update(payload.get("punctuation") or {})
    rules: dict[str, dict] = {}
    for name, doc in (payload.get("rules") or {}).items():
        _validate(doc, f"{resolved.name}:{name}")
        doc.setdefault("_file", f"{name}.yaml")
        rules[doc["type"]] = doc
    bundle = (rules, punctuation, payload.get("profiles") or {})
    _JSON_RULES_CACHE[key] = bundle
    return bundle


def _apply_profile(punctuation: dict, profiles: dict[str, dict], profile: str | None) -> dict:
    if not profile:
        return punctuation
    if profile not in profiles:
        available = ", ".join(sorted(profiles)) or "(无)"
        raise RuleError(f"未知的期刊方言 profile: {profile}；可用: {available}")
    merged = dict(punctuation)
    merged.update(profiles[profile].get("punctuation") or {})
    return merged


def _load_bundled_json():
    """加载包内预编译 rules.json 并进程内常驻缓存（零 PyYAML 依赖、零重复 stat）。"""
    global _BUNDLED_JSON_CACHE
    if _BUNDLED_JSON_CACHE is None:
        _BUNDLED_JSON_CACHE = _load_from_json(JSON_RULES)
    return _BUNDLED_JSON_CACHE


def load_profiles(rules_dir: str | pathlib.Path | None = None) -> dict[str, dict]:
    """加载全部期刊方言配置，返回 ``{name: profile_dict}``。"""
    if rules_dir is None and JSON_RULES.is_file():
        _, _, profiles = _load_bundled_json()
        if profiles:
            return profiles
    directory = pathlib.Path(rules_dir) if rules_dir else RULES_DIR
    if yaml is not None and directory.is_dir():
        _, _, profiles = _load_yaml_bundle(directory)
        if profiles:
            return profiles
    for candidate in (directory / "rules.json", JSON_RULES):
        if candidate.is_file():
            _, _, profiles = _load_from_json(candidate)
            if profiles:
                return profiles
    return {}


def available_profiles(rules_dir: str | pathlib.Path | None = None) -> list[str]:
    return sorted(load_profiles(rules_dir))


def load_rules(rules_dir: str | pathlib.Path | None = None, profile: str | None = None):
    """返回 ``(rules, punctuation)``。

    rules 形如 ``{"book": {...}, "journal": {...}}``；
    punctuation 为全局标点配置，可在 rules/index.yaml 中覆盖，也可由 ``profile`` 覆盖。

    默认（未指定自定义 ``rules_dir``）优先从包内单文件 ``rules.json`` 读取并常驻缓存：
    - 零 PyYAML 运行时依赖；
    - 冷加载比逐文件解析 70+ 个 YAML 快约 6×；
    - 批量调用避免每条执行 70+ 次 ``stat()``，吞吐提升约 30×。
    指定自定义 ``rules_dir`` 时优先读该目录 YAML（热感知 mtime 变更），再回退 JSON。
    """
    if rules_dir is None and JSON_RULES.is_file():
        rules, punctuation, profiles = _load_bundled_json()
        if rules:
            return rules, _apply_profile(dict(punctuation), profiles, profile)

    directory = pathlib.Path(rules_dir) if rules_dir else RULES_DIR

    if yaml is not None and directory.is_dir():
        rules, punctuation, profiles = _load_yaml_bundle(directory)
        if rules:
            return rules, _apply_profile(dict(punctuation), profiles, profile)

    for candidate in (directory / "rules.json", JSON_RULES):
        if candidate.is_file():
            rules, punctuation, profiles = _load_from_json(candidate)
            if rules:
                return rules, _apply_profile(dict(punctuation), profiles, profile)

    raise RuleError(
        f"未能加载规则：{directory} 下既没有 YAML 规则，也没有 rules.json"
    )


def export_rules(target: str | pathlib.Path, rules_dir: str | pathlib.Path | None = None) -> pathlib.Path:
    """把规则与方言导出为单个 JSON 文件，供免安装环境（如内嵌技能包）使用。"""
    rules, punctuation = load_rules(rules_dir)
    profiles = load_profiles(rules_dir)
    payload = {"punctuation": punctuation, "rules": rules, "profiles": profiles}
    path = pathlib.Path(target)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")
    return path


def available_types(rules_dir: str | pathlib.Path | None = None) -> list[str]:
    rules, _ = load_rules(rules_dir)
    return sorted(rules)
