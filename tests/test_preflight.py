import json

import pytest
from cn_legal_citation.cli import main
from cn_legal_citation.preflight import validate_entry


@pytest.mark.parametrize("year", ["", "20X6", "2025-2026", "0000"])
def test_compare_rejects_malformed_year(tmp_path, capsys, year):
    path = tmp_path / "batch.json"
    item = dict(type="journal", data=dict(authors=["甲"], title="示例", journal="刊", issue=1, year=year))
    path.write_text(json.dumps([item]), encoding="utf8")
    assert main(["compare", "--file", str(path), "--to", "faxue_yanjiu"]) == 2
    assert "第 1 条" in capsys.readouterr().err


def test_leap_day():
    data = dict(authors=["甲"], title="示例", account="甲", month=2, day=29, year=2024)
    validate_entry(dict(type="wechat", data=data))
    with pytest.raises(ValueError):
        validate_entry(dict(type="wechat", data=dict(data, year=2025)))


def test_missing_issue():
    with pytest.raises(ValueError, match="issue"):
        validate_entry(dict(type="journal", data=dict(authors=["甲"], title="示例", journal="刊", year=2025)))
