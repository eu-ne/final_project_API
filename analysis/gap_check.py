"""
자치구별 기관 수 차이 원인 확인 (11/27 피드백 2번: 영등포구 −22곳, 동작구 −12곳)

세 시점의 기관 수를 나란히 놓고, 6월 → 11월 사이에 목록에서 빠지거나 새로 생긴 기관을 찾습니다.

    ① KOSIS 2025         (data/raw/kosis)  자치구별 기관 수 통계
    ② 공단 파일 2026-06   (data/raw/nhis)   기관별 목록 + 기관유형코드
    ③ 공단 API 2026-11    (data/processed/API_clean.csv) 기관별 목록 + 기관유형코드

②와 ③은 기관 하나하나의 목록이라 "어느 기관이 빠졌는지"를 알 수 있습니다.
①은 숫자만 있어서 기관 단위 비교는 ②·③ 사이에서만 합니다.

실행:  python analysis/gap_check.py                (기본: 영등포구, 동작구)
       python analysis/gap_check.py 강서구 성북구   (다른 구 지정)
결과:  data/processed/gap_summary.csv   25개 구 × 2개 서비스의 세 시점 기관 수
       data/processed/gap_detail.csv    지정한 구에서 빠진 기관·새로 생긴 기관 목록

주의: 목록에서 빠진 이유(폐업, 지정 취소, 지정 미갱신, 기관기호 변경 등)는 이 자료로 알 수 없습니다.
      사례로 쓸 때는 공단 장기요양기관 검색 등에서 한 곳씩 직접 확인해야 합니다.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.pipeline import (API_CLEAN_FILE, GU_CODE, PROCESSED_DIR, SEOUL_GU,  # noqa: E402
                          SERVICES, build_kosis, find_files, load_api)

NHIS_DIR = ROOT / "data" / "raw" / "nhis"
NHIS_PATTERN = "국민건강보험공단_장기요양기관*시설별*현황*.xlsx"
CODE_TO_SERVICE = {"B01": "방문요양", "C01": "방문요양", "B05": "방문간호", "C05": "방문간호"}
CODE_TO_GU = {v: k for k, v in GU_CODE.items()}
DEFAULT_DISTRICTS = ["영등포구", "동작구"]
CSV_OPTIONS = {"index": False, "encoding": "utf-8-sig"}   # 엑셀로 바로 열어볼 수 있게 BOM 포함


# ------------------------------------------------------------------
# 자료 읽기
# ------------------------------------------------------------------
def load_nhis() -> tuple[pd.DataFrame, str]:
    """공단 시설별 현황 → 서울 방문요양·방문간호 기관 목록 (기관기호 × 유형코드 1행)"""
    path = find_files(NHIS_DIR, NHIS_PATTERN)
    if not path:
        raise FileNotFoundError(f"{NHIS_DIR} 에서 공단 시설별 현황 파일을 찾지 못했습니다.")
    path = path[0]
    date = re.search(r"(\d{8})", path.name)
    date = date.group(1) if date else "날짜미상"

    general = pd.read_excel(path, sheet_name="일반현황", dtype=str)
    # 기관유형코드는 '입소인원'과 '인력현황' 시트에 나뉘어 있어 두 시트를 합쳐 빠짐없이 모음
    types = pd.concat([
        pd.read_excel(path, sheet_name=s, dtype=str)[["장기요양기관코드", "기관유형코드"]]
        for s in ("입소인원", "인력현황")
    ]).drop_duplicates()

    seoul = general[general["시도코드"] == "11"]
    df = seoul.merge(types, on="장기요양기관코드", how="inner")
    df["서비스"] = df["기관유형코드"].map(CODE_TO_SERVICE)
    df = df[df["서비스"].notna()].copy()
    df["자치구"] = df["시군구코드"].map(CODE_TO_GU)
    return df.rename(columns={
        "장기요양기관코드": "기관기호", "장기요양기관이름": "기관명",
        "지정일자": "지정일", "기관별 상세주소": "주소",
    })[["자치구", "서비스", "기관기호", "기관유형코드", "기관명", "지정일", "주소"]], date


def load_api_target() -> tuple[pd.DataFrame, str]:
    api = load_api(PROCESSED_DIR / API_CLEAN_FILE)
    date = str(api["수집일시_KST"].iloc[0])[:10].replace("-", "") if "수집일시_KST" in api else "날짜미상"
    api = api[api["서비스유형_분류"].isin(SERVICES)].rename(columns={
        "자치구_변환": "자치구", "서비스유형_분류": "서비스", "longTermAdminSym": "기관기호",
        "adminPttnCd": "기관유형코드", "adminNm": "기관명", "longTermPeribRgtDt": "지정일",
    })
    return api[["자치구", "서비스", "기관기호", "기관유형코드", "기관명", "지정일"]], date


# ------------------------------------------------------------------
# 비교
# ------------------------------------------------------------------
def make_summary(kosis: pd.DataFrame, nhis: pd.DataFrame, api: pd.DataFrame,
                 nhis_date: str, api_date: str) -> pd.DataFrame:
    """25개 구 × 2개 서비스: KOSIS 2025, 공단 6월, API 11월 기관 수와 차이"""
    full = pd.MultiIndex.from_product([SEOUL_GU, SERVICES], names=["자치구", "서비스"])
    k = kosis.melt(id_vars="자치구", value_vars=[f"{s}_기관수" for s in SERVICES],
                   var_name="서비스", value_name="KOSIS_2025")
    k["서비스"] = k["서비스"].str.replace("_기관수", "", regex=False)
    k = k.set_index(["자치구", "서비스"])["KOSIS_2025"]
    n = nhis.groupby(["자치구", "서비스"]).size().reindex(full, fill_value=0)
    a = api.groupby(["자치구", "서비스"]).size().reindex(full, fill_value=0)

    out = pd.DataFrame({
        "KOSIS_2025": k.reindex(full),
        f"공단_{nhis_date}": n,
        f"API_{api_date}": a,
    }).reset_index()
    out["차이_KOSIS→API"] = out[f"API_{api_date}"] - out["KOSIS_2025"]
    out["차이_KOSIS→공단"] = out[f"공단_{nhis_date}"] - out["KOSIS_2025"]
    out["차이_공단→API"] = out[f"API_{api_date}"] - out[f"공단_{nhis_date}"]
    return out


def make_detail(nhis: pd.DataFrame, api: pd.DataFrame, districts: list[str],
                nhis_date: str, api_all_codes: set[str]) -> pd.DataFrame:
    """지정한 구에서 6월 목록에만 있는 기관(빠짐)과 11월 API에만 있는 기관(새로 생김)

    api_all_codes: 서비스와 관계없이 API에 있는 모든 기관기호
                   (방문요양만 그만두고 다른 서비스는 계속하는 기관을 구분하기 위함)
    """
    key = ["기관기호", "기관유형코드"]
    rows = []
    for gu in districts:
        n = nhis[nhis["자치구"] == gu]
        a = api[api["자치구"] == gu]
        m = n.merge(a, on=key, how="outer", suffixes=("_공단", "_API"), indicator=True)
        for _, r in m.iterrows():
            if r["_merge"] == "both":
                continue
            if r["_merge"] == "left_only":
                status = "빠짐"
                reason = ("기관은 API에 남아 있으나 이 서비스만 없음"
                          if r["기관기호"] in api_all_codes else "기관 자체가 API 목록에 없음")
                name, svc, date, addr = r["기관명_공단"], r["서비스_공단"], r["지정일_공단"], r.get("주소", "")
            else:
                status = "새로 생김"
                reason = f"{nhis_date} 이후 지정" if str(r["지정일_API"]) > nhis_date else "공단 파일에 없던 기관"
                name, svc, date, addr = r["기관명_API"], r["서비스_API"], r["지정일_API"], ""
            rows.append({"자치구": gu, "서비스": svc, "구분": status, "설명": reason,
                         "기관기호": r["기관기호"], "기관유형코드": r["기관유형코드"],
                         "기관명": name, "지정일": date, "주소": addr})
    detail = pd.DataFrame(rows)
    if detail.empty:
        return detail
    return detail.sort_values(["자치구", "서비스", "구분", "지정일"]).reset_index(drop=True)


# ------------------------------------------------------------------
# 실행
# ------------------------------------------------------------------
def main(argv: list[str]) -> None:
    districts = argv or DEFAULT_DISTRICTS
    bad = [d for d in districts if d not in SEOUL_GU]
    if bad:
        sys.exit(f"서울시 자치구가 아닙니다: {bad}")

    kosis = build_kosis()
    nhis, nhis_date = load_nhis()
    api, api_date = load_api_target()
    api_all_codes = set(load_api(PROCESSED_DIR / API_CLEAN_FILE)["longTermAdminSym"])

    summary = make_summary(kosis, nhis, api, nhis_date, api_date)
    detail = make_detail(nhis, api, districts, nhis_date, api_all_codes)
    summary.to_csv(PROCESSED_DIR / "gap_summary.csv", **CSV_OPTIONS)
    detail.to_csv(PROCESSED_DIR / "gap_detail.csv", **CSV_OPTIONS)

    cols = ["KOSIS_2025", f"공단_{nhis_date}", f"API_{api_date}"]
    print(f"\n=== 세 시점 기관 수 (KOSIS 2025 → 공단 {nhis_date} → API {api_date}) ===")
    seoul = summary.groupby("서비스")[cols].sum()
    for svc, r in seoul.iterrows():
        print(f"서울 전체 {svc}: {r.iloc[0]:,} → {r.iloc[1]:,} → {r.iloc[2]:,}")
    for gu in districts:
        for svc in SERVICES:
            r = summary[(summary["자치구"] == gu) & (summary["서비스"] == svc)].iloc[0]
            d = detail[(detail["자치구"] == gu) & (detail["서비스"] == svc)] if not detail.empty else detail
            gone = (d["구분"] == "빠짐").sum() if len(d) else 0
            new = (d["구분"] == "새로 생김").sum() if len(d) else 0
            print(f"{gu} {svc}: {r[cols[0]]} → {r[cols[1]]} → {r[cols[2]]}"
                  f"   (공단→API 사이 빠짐 {gone}곳, 새로 생김 {new}곳)")

    print("\n저장: data/processed/gap_summary.csv, data/processed/gap_detail.csv")
    print("주의: 목록에서 빠진 이유는 이 자료로 확정할 수 없습니다. 사례로 쓸 기관은 직접 확인하세요.")


if __name__ == "__main__":
    main(sys.argv[1:])
