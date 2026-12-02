"""
analysis/gap_check.py 테스트 (실제 자료로 영등포구·동작구 수치 확인)

실행:  python -m pytest tests/test_gap_check.py -v
"""

import pytest

from analysis import gap_check as gc
from app.pipeline import API_CLEAN_FILE, PROCESSED_DIR, build_kosis, load_api


@pytest.fixture(scope="module")
def data():
    kosis = build_kosis()
    nhis, nhis_date = gc.load_nhis()
    api, api_date = gc.load_api_target()
    all_codes = set(load_api(PROCESSED_DIR / API_CLEAN_FILE)["longTermAdminSym"])
    summary = gc.make_summary(kosis, nhis, api, nhis_date, api_date)
    detail = gc.make_detail(nhis, api, ["영등포구", "동작구"], nhis_date, all_codes)
    return summary, detail, nhis_date, api_date


def _row(summary, gu, svc):
    return summary[(summary["자치구"] == gu) & (summary["서비스"] == svc)].iloc[0]


def test_summary_has_50_keys(data):
    summary, *_ = data
    assert len(summary) == 50


def test_kosis_and_api_match_check_table(data):
    summary, _, _, api_date = data
    r = _row(summary, "영등포구", "방문요양")
    assert r["KOSIS_2025"] == 120 and r[f"API_{api_date}"] == 98 and r["차이_KOSIS→API"] == -22
    r = _row(summary, "동작구", "방문요양")
    assert r["차이_KOSIS→API"] == -12


def test_gone_and_new_add_up(data):
    """공단(6월) 수 − 빠짐 + 새로 생김 = API(11월) 수"""
    summary, detail, nhis_date, api_date = data
    for gu in ("영등포구", "동작구"):
        for svc in ("방문요양", "방문간호"):
            r = _row(summary, gu, svc)
            d = detail[(detail["자치구"] == gu) & (detail["서비스"] == svc)]
            gone = (d["구분"] == "빠짐").sum()
            new = (d["구분"] == "새로 생김").sum()
            assert r[f"공단_{nhis_date}"] - gone + new == r[f"API_{api_date}"]


def test_yeongdeungpo_case(data):
    _, detail, *_ = data
    d = detail[(detail["자치구"] == "영등포구") & (detail["서비스"] == "방문요양")]
    assert (d["구분"] == "빠짐").sum() == 21
    assert (d["설명"] == "기관은 API에 남아 있으나 이 서비스만 없음").sum() == 2
