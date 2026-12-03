"""
collect_api.py 테스트: 원본 덮어쓰기 방지, 인증키 없음·호출 실패 시 기존 정리본 유지
"""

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


def _setup_dirs(monkeypatch, tmp_path):
    """테스트용 임시 폴더로 경로를 바꾸고, 실제 샘플 파일을 복사해 둠"""
    sample = tmp_path / "sample" / "api_sample.csv"
    sample.parent.mkdir()
    sample.write_bytes(collect_api.SAMPLE_PATH.read_bytes())
    monkeypatch.setattr(collect_api, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(collect_api, "PROCESSED_DIR", tmp_path / "processed")
    monkeypatch.setattr(collect_api, "SAMPLE_PATH", sample)
    return tmp_path / "processed" / "API_clean.csv"


def test_no_key_keeps_existing_clean_file(monkeypatch, tmp_path):
    out = _setup_dirs(monkeypatch, tmp_path)
    out.parent.mkdir()
    out.write_text("기존 정리본\n", encoding="utf-8")
    monkeypatch.setattr(collect_api, "get_service_key", lambda: None)

    collect_api.main([])

    assert out.read_text(encoding="utf-8") == "기존 정리본\n"   # 덮어쓰지 않음


def test_api_failure_keeps_existing_clean_file(monkeypatch, tmp_path):
    out = _setup_dirs(monkeypatch, tmp_path)
    out.parent.mkdir()
    out.write_text("기존 정리본\n", encoding="utf-8")
    monkeypatch.setattr(collect_api, "get_service_key", lambda: "가짜키")

    def fail(key):
        raise collect_api.ApiError("테스트용 실패")
    monkeypatch.setattr(collect_api, "collect_all", fail)

    collect_api.main([])

    assert out.read_text(encoding="utf-8") == "기존 정리본\n"


def test_no_key_no_clean_no_raw_uses_sample(monkeypatch, tmp_path):
    out = _setup_dirs(monkeypatch, tmp_path)
    monkeypatch.setattr(collect_api, "get_service_key", lambda: None)

    collect_api.main([])

    df = pd.read_csv(out, dtype=str)
    assert df["자치구_변환"].nunique() == 25        # 샘플도 25개 구 전체


def test_fallback_option_rebuilds_from_given_csv(monkeypatch, tmp_path):
    out = _setup_dirs(monkeypatch, tmp_path)
    out.parent.mkdir()
    out.write_text("기존 정리본\n", encoding="utf-8")
    monkeypatch.setattr(collect_api, "get_service_key", lambda: None)
    given = tmp_path / "my.csv"
    given.write_bytes(collect_api.SAMPLE_PATH.read_bytes())   # 지정할 CSV

    collect_api.main(["--fallback", str(given)])

    df = pd.read_csv(out, dtype=str)
    assert len(df) > 0 and "자치구_변환" in df.columns      # 지정한 파일로 다시 만들어짐


def test_no_clean_file_uses_latest_raw_snapshot(monkeypatch, tmp_path):
    out = _setup_dirs(monkeypatch, tmp_path)
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    sample = pd.read_csv(collect_api.SAMPLE_PATH, dtype=str, keep_default_na=False)
    sample.head(3)[collect_api.RAW_COLUMNS].to_csv(raw_dir / "API_20261119.csv", index=False)
    sample.head(5)[collect_api.RAW_COLUMNS].to_csv(raw_dir / "API_20261130.csv", index=False)
    monkeypatch.setattr(collect_api, "get_service_key", lambda: None)

    collect_api.main([])

    assert len(pd.read_csv(out, dtype=str)) == 5   # 가장 최근(11/30) 원본 사용
