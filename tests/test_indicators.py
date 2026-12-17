"""
지표 계산·예외 처리 테스트

실행:  python -m pytest -v
(먼저 python build_data.py 로 data/processed/kosis_2025.csv 를 만들어 두어야 함)
"""

import pandas as pd
import pytest

from app import indicators as ind
from app import pipeline
from app.pipeline import Dataset, load_dataset


@pytest.fixture(scope="module")
def ds():
    return load_dataset()


# ---------------- 정상 계산 ----------------
def test_seoul_level(ds):
    assert ind.seoul_level(ds, "방문요양")["천명당_기관수"] == 16.35
    assert ind.seoul_level(ds, "방문간호")["천명당_기관수"] == 0.90


def test_indicator_hand_calc(ds):
    r = ind.get_indicator(ds, "강동구", "방문요양")["결과"]
    assert r["천명당_기관수"] == 17.08
    assert r["서울대비_차이"] == round(17.076218 - 16.350929, 2)


def test_ranking_sorted_25(ds):
    rows = ind.get_ranking(ds, "방문요양")["결과"]
    assert len(rows) == 25
    values = [r["천명당_기관수"] for r in rows]
    assert values == sorted(values, reverse=False)
    assert rows[0]["순위"] == 1


def test_zero_institutions_is_zero_not_error(ds):
    r = ind.get_indicator(ds, "광진구", "방문간호")["결과"]
    assert r["기관수"] == 0 and r["천명당_기관수"] == 0.0 and r["비고"] is None


def test_api_count_kept_separate(ds):
    r = ind.get_indicator(ds, "영등포구", "방문요양")["결과"]
    assert r["기관수"] == 120            # KOSIS 2025
    assert r["API_2026_기록수"] == 98     # API 2026, 지표에는 미포함


def test_short_name_accepted(ds):
    assert ind.get_indicator(ds, "종로", "방문요양")["결과"]["자치구"] == "종로구"


# ---------------- 예외 처리 ----------------
@pytest.mark.parametrize("district", [None, "", "   ", "부산진구", "서울시"])
def test_invalid_district(ds, district):
    with pytest.raises(ind.InputError):
        ind.get_indicator(ds, district, "방문요양")


@pytest.mark.parametrize("service", [None, "", "방문목욕", "visit"])
def test_invalid_service(ds, service):
    with pytest.raises(ind.InputError):
        ind.get_ranking(ds, service)


def test_compare_needs_two(ds):
    with pytest.raises(ind.InputError):
        ind.get_compare(ds, "종로구", "방문요양")
    out = ind.get_compare(ds, "종로구, 중구,종로구", "방문간호")["결과"]
    assert [r["자치구"] for r in out] == ["종로구", "중구"]


def test_zero_population_not_computable(ds):
    k = ds.kosis.copy()
    k.loc[k["자치구"] == "중구", "인정자"] = 0
    r = ind.get_indicator(Dataset(k, ds.api, None), "중구", "방문요양")["결과"]
    assert r["천명당_기관수"] is None and r["순위"] is None and r["비고"] == ind.NOT_COMPUTABLE


def test_no_result_message(ds):
    empty = ds.api.iloc[0:0]
    out = ind.get_institutions(Dataset(ds.kosis, empty, None), "종로구", "방문요양")
    assert out["건수"] == 0 and out["message"] == ind.NO_RESULT_MSG


def test_fallback_to_sample(monkeypatch, tmp_path):
    # processed 폴더가 비어 있고 raw 도 없으면 sample 사용
    monkeypatch.setattr(pipeline, "PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(pipeline, "RAW_DIR", tmp_path)
    d = load_dataset()
    assert "sample" in d.sources["kosis"] and "sample" in d.sources["api"]
    assert d.api["자치구_변환"].nunique() == 25     # 샘플도 25개 구 전체


# ---------------- FastAPI (설치된 경우에만) ----------------
def test_fastapi_endpoints():
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient
    from app.main import app

    c = TestClient(app)
    assert c.get("/health").status_code == 200
    assert c.get("/indicator", params={"district": "강동구", "service": "방문요양"}).json()["결과"]["천명당_기관수"] == 17.08
    bad = c.get("/indicator", params={"district": "없는구", "service": "방문요양"})
    assert bad.status_code == 400 and "자치구" in bad.json()["message"]
    assert c.get("/ranking").status_code == 400
    assert len(c.get("/institutions", params={"district": "광진구", "service": "방문간호"}).json()["결과"]) == 2
