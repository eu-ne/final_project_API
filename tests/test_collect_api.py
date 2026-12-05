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


# ------------------------------------------------------------------
# 12/05 추가: .env 읽기, 인증키 가리기, 0건·일부 수집 시 덮어쓰기 방지
# ------------------------------------------------------------------
import pytest


@pytest.mark.parametrize("content", [
    "SERVICE_KEY=abc123\n",
    "﻿SERVICE_KEY=abc123\n",                 # 윈도우 메모장 BOM
    "SERVICE_KEY = abc123\n",                    # = 앞뒤 띄어쓰기
    '# 설명 줄\n\nSERVICE_KEY="abc123"\n',        # 주석, 빈 줄, 따옴표
])
def test_service_key_read_from_env_file(monkeypatch, tmp_path, content):
    monkeypatch.delenv("SERVICE_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(content, encoding="utf-8")
    assert collect_api.get_service_key() == "abc123"


def test_empty_key_in_env_example_means_no_key(monkeypatch, tmp_path):
    monkeypatch.delenv("SERVICE_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("SERVICE_KEY=\n", encoding="utf-8")
    assert collect_api.get_service_key() is None


def test_error_message_hides_service_key():
    key = "ab+c/d=="
    msg = f"url?serviceKey={key} / encoded serviceKey=ab%2Bc%2Fd%3D%3D"
    hidden = collect_api.hide_key(msg, key)
    assert "ab+c" not in hidden and "ab%2Bc" not in hidden
    assert hidden.count("***") == 2


def test_fetch_failure_message_does_not_show_key(monkeypatch, capsys):
    import requests

    def fail(url, params, timeout):
        raise requests.ConnectionError(f"failed url?serviceKey={params['serviceKey']}")

    monkeypatch.setattr(collect_api.requests, "get", fail)
    monkeypatch.setattr(collect_api.time, "sleep", lambda s: None)
    with pytest.raises(collect_api.ApiError) as err:
        collect_api.fetch_page("SECRETKEY", 1)
    assert "SECRETKEY" not in str(err.value)
    assert "SECRETKEY" not in capsys.readouterr().out


@pytest.mark.parametrize("pages", [
    [([], 0)],                                   # 0건 응답
    [([{"x": "1"}], 3), ([], 3)],                # 3건 중 1건만 받음
])
def test_empty_or_partial_collection_keeps_existing_clean_file(monkeypatch, tmp_path, pages):
    out = _setup_dirs(monkeypatch, tmp_path)
    out.parent.mkdir()
    out.write_text("기존 정리본\n", encoding="utf-8")
    monkeypatch.setattr(collect_api, "get_service_key", lambda: "KEY")
    monkeypatch.setattr(collect_api.time, "sleep", lambda s: None)
    responses = iter(pages)
    monkeypatch.setattr(collect_api, "fetch_page", lambda key, page: next(responses))

    collect_api.main([])

    assert out.read_text(encoding="utf-8") == "기존 정리본\n"
    assert not list((tmp_path / "raw").glob("API_*.csv"))   # 원본도 저장하지 않음
