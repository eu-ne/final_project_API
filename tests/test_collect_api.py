import pandas as pd

import collect_api


def test_raw_snapshot_does_not_overwrite_existing_file(monkeypatch, tmp_path):
    monkeypatch.setattr(collect_api, "RAW_DIR", tmp_path)

    original = collect_api.save_raw_snapshot(pd.DataFrame({"value": ["original"]}), "20261130")
    second = collect_api.save_raw_snapshot(pd.DataFrame({"value": ["new"]}), "20261130")

    assert original.name == "API_20261130.csv"
    assert second.name == "API_20261130_2.csv"
    assert pd.read_csv(original)["value"].tolist() == ["original"]
    assert pd.read_csv(second)["value"].tolist() == ["new"]
