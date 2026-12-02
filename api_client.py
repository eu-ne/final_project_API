"""
FastAPI 호출 모듈 (Streamlit 화면에서 사용)

Streamlit 쪽에서는 서버 주소, 오류 처리를 신경 쓰지 않고 함수만 부르면 됩니다.

    from api_client import get_indicator, to_dataframe

    res = get_indicator("영등포구", "방문요양")
    if res.ok:
        st.metric("1,000명당 기관 수", res.data["결과"]["천명당_기관수"])
    else:
        st.warning(res.message)

모든 함수는 ApiResult 를 돌려줍니다.
    ok      : 성공 여부 (True/False)
    data    : 서버 응답 JSON (dict). 실패하면 None
    message : 화면에 그대로 보여줄 안내 문구 (성공이어도 '조회 결과 없음' 안내가 들어갈 수 있음)

서버 주소는 환경변수 API_BASE_URL 로 바꿀 수 있습니다. 기본값은 http://127.0.0.1:8000
연결만 확인하려면:  python api_client.py
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import pandas as pd
import requests

BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
TIMEOUT = 10  # 초

SERVER_DOWN_MSG = ("FastAPI 서버에 연결할 수 없습니다. "
                   "터미널에서 'uvicorn app.main:app --reload'가 실행 중인지 확인하세요.")
TIMEOUT_MSG = "서버 응답이 늦어 조회를 중단했습니다. 잠시 후 다시 시도하세요."


@dataclass
class ApiResult:
    ok: bool
    data: dict | None = None
    message: str | None = None


# ------------------------------------------------------------------
# 공통 호출
# ------------------------------------------------------------------
def _get(path: str, params: dict | None = None, session: Any = None,
         base_url: str | None = None) -> ApiResult:
    """GET 요청 한 번. 어떤 오류가 나도 예외를 밖으로 던지지 않고 ApiResult 로 돌려줌"""
    http = session or requests
    url = f"{base_url if base_url is not None else BASE_URL}{path}"
    try:
        res = http.get(url, params=params, timeout=TIMEOUT)
    except requests.exceptions.Timeout:
        return ApiResult(False, message=TIMEOUT_MSG)
    except requests.exceptions.ConnectionError:
        return ApiResult(False, message=SERVER_DOWN_MSG)
    except Exception as e:  # noqa: BLE001 - 화면이 멈추지 않도록 모두 안내 문구로 변환
        return ApiResult(False, message=f"요청 중 오류가 발생했습니다: {e}")

    try:
        body = res.json()
    except ValueError:
        return ApiResult(False, message=f"서버 응답을 읽을 수 없습니다. (상태 코드 {res.status_code})")

    if res.status_code == 200:
        # 정상 응답이지만 0건이면 서버가 message 를 함께 보냄
        return ApiResult(True, data=body, message=body.get("message"))
    if res.status_code == 400:
        return ApiResult(False, data=body, message=body.get("message", "입력값을 확인하세요."))
    if res.status_code == 422:
        return ApiResult(False, data=body, message="입력 형식이 올바르지 않습니다.")
    return ApiResult(False, data=body,
                     message=body.get("message", f"서버 오류가 발생했습니다. (상태 코드 {res.status_code})"))


# ------------------------------------------------------------------
# 엔드포인트별 함수 (Streamlit 에서 부를 함수)
# ------------------------------------------------------------------
def check_health(**kw) -> ApiResult:
    """서버 상태와 사용 중인 데이터 출처"""
    return _get("/health", **kw)


def get_districts(**kw) -> ApiResult:
    """25개 자치구 목록 → res.data['자치구']"""
    return _get("/districts", **kw)


def get_services(**kw) -> ApiResult:
    """서비스 유형 목록 → res.data['서비스']"""
    return _get("/services", **kw)


def get_indicator(district: str, service: str, **kw) -> ApiResult:
    """선택 자치구 지표 → res.data['결과'], res.data['서울시_전체']"""
    return _get("/indicator", {"district": district, "service": service}, **kw)


def get_ranking(service: str, **kw) -> ApiResult:
    """25개 구 지표 정렬 → res.data['결과'] (리스트)"""
    return _get("/ranking", {"service": service}, **kw)


def get_compare(districts: list[str] | str, service: str, **kw) -> ApiResult:
    """여러 구 비교. districts 는 ['종로구', '중구'] 리스트나 '종로구,중구' 문자열 모두 가능"""
    if isinstance(districts, (list, tuple)):
        districts = ",".join(districts)
    return _get("/compare", {"districts": districts, "service": service}, **kw)


def get_institutions(district: str, service: str, **kw) -> ApiResult:
    """API 2026 기관 목록 → res.data['결과'] (리스트), res.data['건수']"""
    return _get("/institutions", {"district": district, "service": service}, **kw)


# ------------------------------------------------------------------
# 표·그래프용 변환
# ------------------------------------------------------------------
def to_dataframe(res: ApiResult) -> pd.DataFrame:
    """res.data['결과'] 를 표로 변환. 실패했거나 결과가 없으면 빈 표"""
    if not res.ok or not res.data:
        return pd.DataFrame()
    rows = res.data.get("결과")
    if rows is None:
        return pd.DataFrame()
    if isinstance(rows, dict):          # /indicator 는 1건(dict)
        rows = [rows]
    return pd.DataFrame(rows)


# ------------------------------------------------------------------
# 연결 확인:  python api_client.py
# ------------------------------------------------------------------
if __name__ == "__main__":
    print(f"서버 주소: {BASE_URL}\n")
    checks = [
        ("서버 상태", check_health()),
        ("자치구 목록", get_districts()),
        ("영등포구 방문요양 지표", get_indicator("영등포구", "방문요양")),
        ("방문간호 순위", get_ranking("방문간호")),
        ("종로구·중구 비교", get_compare(["종로구", "중구"], "방문요양")),
        ("광진구 방문간호 기관 목록", get_institutions("광진구", "방문간호")),
        ("[예외] 없는 자치구", get_indicator("없는구", "방문요양")),
        ("[예외] 없는 서비스", get_ranking("방문목욕")),
    ]
    for name, res in checks:
        status = "성공" if res.ok else "실패"
        detail = res.message or ""
        if res.ok and res.data and isinstance(res.data.get("결과"), list):
            detail = detail or f"{len(res.data['결과'])}건"
        print(f"[{status}] {name}  {detail}")
    print("\n'[예외]' 두 줄은 '실패'와 안내 문구가 나와야 정상입니다.")
