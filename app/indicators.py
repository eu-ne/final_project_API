"""
지표 계산 모듈 (FastAPI 와 분리해 단독 테스트 가능)

공급지표 = 해당 서비스 기관 수 ÷ 장기요양 인정자 수 × 1,000   (KOSIS 2025 기준)
서울시 전체 = 25개 구 기관 수 합계 ÷ 25개 구 인정자 합계 × 1,000 (구별 지표 평균 아님)
API 2026 기록 수는 비교용으로만 따로 표시하고 지표 계산에 섞지 않음
"""

from __future__ import annotations

import math

import pandas as pd

from .pipeline import SEOUL_GU, SERVICES, Dataset, api_counts

NO_RESULT_MSG = "해당 조건의 조회 결과가 없습니다"
NOT_COMPUTABLE = "계산 불가 (인정자 수 0)"


class InputError(ValueError):
    """사용자 입력 오류 → 400 응답"""


# ------------------------------------------------------------------
# 입력 검증
# ------------------------------------------------------------------
def check_district(value: str | None) -> str:
    if value is None or not value.strip():
        raise InputError("자치구를 입력하세요. 예: 종로구")
    name = value.strip()
    if name not in SEOUL_GU and name + "구" in SEOUL_GU:   # '종로' → '종로구'
        name += "구"
    if name not in SEOUL_GU:
        raise InputError(f"'{value}'은(는) 서울시 자치구가 아닙니다. /districts 에서 목록을 확인하세요.")
    return name


def check_service(value: str | None) -> str:
    if value is None or not value.strip():
        raise InputError("서비스 유형을 입력하세요. 방문요양 또는 방문간호")
    name = value.strip()
    if name not in SERVICES:
        raise InputError(f"'{value}'은(는) 지원하지 않는 서비스 유형입니다. 방문요양 또는 방문간호만 가능합니다.")
    return name


def check_districts(value: str | None) -> list[str]:
    """'종로구,중구' 형태의 비교 자치구 목록"""
    if value is None or not value.strip():
        raise InputError("비교할 자치구를 쉼표로 구분해 입력하세요. 예: 종로구,중구")
    names = [check_district(v) for v in value.split(",") if v.strip()]
    if len(names) < 2:
        raise InputError("비교하려면 자치구를 2개 이상 입력하세요.")
    return list(dict.fromkeys(names))   # 중복 제거, 순서 유지


# ------------------------------------------------------------------
# 계산
# ------------------------------------------------------------------
def per_1000(count: float, population: float) -> float | None:
    """인정자 수가 0 이거나 비어 있으면 None (0으로 나누지 않음)"""
    if population is None or pd.isna(population) or population <= 0:
        return None
    return count / population * 1000


def _round(x: float | None, digits: int = 2) -> float | None:
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(x, digits)


def seoul_level(ds: Dataset, service: str) -> dict:
    k = ds.kosis
    pop = int(k["인정자"].sum())
    cnt = int(k[f"{service}_기관수"].sum())
    return {"인정자": pop, "기관수": cnt, "천명당_기관수": _round(per_1000(cnt, pop))}


def ranking_table(ds: Dataset, service: str) -> pd.DataFrame:
    """25개 구 지표 표 (천명당 기관 수 내림차순, 계산 불가는 맨 뒤)"""
    k = ds.kosis[["자치구", "시군구코드", "인정자", f"{service}_기관수"]].copy()
    k = k.rename(columns={f"{service}_기관수": "기관수"})
    k["천명당_기관수"] = [per_1000(c, p) for c, p in zip(k["기관수"], k["인정자"])]
    seoul = seoul_level(ds, service)["천명당_기관수"]
    k["서울대비_차이"] = k["천명당_기관수"].map(lambda v: None if v is None else v - seoul)
    k["순위"] = k["천명당_기관수"].rank(ascending=False, method="min")
    k = k.sort_values(["천명당_기관수", "자치구"], ascending=[False, True], na_position="last")

    api = api_counts(ds.api)
    api = api[api["서비스"] == service][["자치구", "API_기록수"]]
    return k.merge(api, on="자치구", how="left").reset_index(drop=True)


def _row_to_dict(row: pd.Series) -> dict:
    v = row["천명당_기관수"]
    computable = v is not None and not pd.isna(v)
    return {
        "자치구": row["자치구"],
        "인정자": int(row["인정자"]),
        "기관수": int(row["기관수"]),
        "천명당_기관수": _round(v) if computable else None,
        "서울대비_차이": _round(row["서울대비_차이"]) if computable else None,
        "순위": int(row["순위"]) if computable else None,
        "비고": None if computable else NOT_COMPUTABLE,
        "API_2026_기록수": int(row["API_기록수"]) if not pd.isna(row["API_기록수"]) else 0,
    }


def _meta(ds: Dataset, service: str) -> dict:
    return {
        "서비스": service,
        "지표_기준": f"KOSIS {ds.kosis['기준연도'].iloc[0]}년",
        "API_수집일시": ds.api_collected_at,
        "주의": "API 2026 기록 수는 기준 시점이 달라 지표 계산에 포함하지 않으며, 2025년과의 차이는 증감 확정치가 아닙니다.",
    }


# ------------------------------------------------------------------
# 엔드포인트에서 부르는 함수
# ------------------------------------------------------------------
def get_indicator(ds: Dataset, district: str | None, service: str | None) -> dict:
    district, service = check_district(district), check_service(service)
    table = ranking_table(ds, service)
    row = table[table["자치구"] == district]
    if row.empty:
        return {**_meta(ds, service), "결과": None, "message": NO_RESULT_MSG}
    return {**_meta(ds, service), "서울시_전체": seoul_level(ds, service),
            "결과": _row_to_dict(row.iloc[0])}


def get_ranking(ds: Dataset, service: str | None) -> dict:
    service = check_service(service)
    table = ranking_table(ds, service)
    return {**_meta(ds, service), "서울시_전체": seoul_level(ds, service),
            "결과": [_row_to_dict(r) for _, r in table.iterrows()]}


def get_compare(ds: Dataset, districts: str | None, service: str | None) -> dict:
    names, service = check_districts(districts), check_service(service)
    table = ranking_table(ds, service).set_index("자치구", drop=False)
    rows = [_row_to_dict(table.loc[n]) for n in names if n in table.index]
    return {**_meta(ds, service), "서울시_전체": seoul_level(ds, service), "결과": rows}


def get_institutions(ds: Dataset, district: str | None, service: str | None) -> dict:
    district, service = check_district(district), check_service(service)
    api = ds.api
    sel = api[(api["자치구_변환"] == district) & (api["서비스유형_분류"] == service)]
    sel = sel.sort_values("adminNm")
    items = [{
        "기관기호": r["longTermAdminSym"],
        "기관명": r["adminNm"],
        "기관유형코드": r["adminPttnCd"],
        "지정일": r.get("longTermPeribRgtDt") or None,
    } for _, r in sel.iterrows()]
    result = {"자치구": district, "서비스": service, "API_수집일시": ds.api_collected_at,
              "건수": len(items), "결과": items}
    if not items:
        result["message"] = NO_RESULT_MSG
    return result
