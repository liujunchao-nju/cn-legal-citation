import json

from cn_legal_citation.cli import main


def test_compare_order_and_changes(tmp_path, capsys):
    path = tmp_path / "items.json"
    item = {"type": "book", "data": {"title": "001", "authors": ["甲"], "year": 2025}}
    path.write_text(json.dumps({"items": [item, item]}), encoding="utf-8")
    assert main(["compare", "--file", str(path), "--to", "chinese_fullwidth", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)["rows"]
    assert [r["index"] for r in rows] == [1, 2]
    assert all(r["changed"] and "001" in r["after"] for r in rows)


def test_compare_same_profile(capsys):
    assert main(["compare", "--file", "examples/samples.json", "--to", "handbook_2nd", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)["rows"]
    assert rows and not any(r["changed"] for r in rows)


def test_compare_invalid_profile():
    assert main(["compare", "--file", "examples/samples.json", "--to", "oops"]) == 2
