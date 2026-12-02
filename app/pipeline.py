"""
데이터 결합 모듈 (엑셀 없이 pandas 에서만 처리)

- KOSIS 2025 수요(DT_35006_N009) → 자치구별 인정자 수
- KOSIS 2025 공급(DT_35006_N021) → 자치구별 방문요양·방문간호 기관 수
- API 2026 정리본(API_clean.csv) → 자치구×서비스 기록 수, 기관 목록
- 파일이 없거나 읽기에 실패하면 data/sample 로 대체
"""

from __future__ import annotations

import fnmatch
import logging
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "kosis"
REFERENCE_DIR = ROOT / "data" / "reference"
PROCESSED_DIR = ROOT / "data" / "processed"
SAMPLE_DIR = ROOT / "data" / "sample"

DEMAND_PATTERN = "수요_*2025*.csv"
SUPPLY_PATTERN = "공급_*2025*.csv"
KOSIS_FILE = "kosis_2025.csv"
API_CLEAN_FILE = "API_clean.csv"
API_SAMPLE_FILE = "api_sample.csv"

KOSIS_YEAR = 2025
SERVICES = ("방문요양", "방문간호")

# 시군구코드 → 자치구 (검증표 04_코드대응표, KOSIS 원본 순서와 동일)
GU_CODE = {
    "종로구": "110", "중구": "140", "용산구": "170", "성동구": "200",
    "광진구": "215", "동대문구": "230", "중랑구": "260", "성북구": "290",
    "강북구": "305", "도봉구": "320", "노원구": "350", "은평구": "380",
    "서대문구": "410", "마포구": "440", "양천구": "470", "강서구": "500",
    "구로구": "530", "금천구": "545", "영등포구": "560", "동작구": "590",
    "관악구": "620", "서초구": "650", "강남구": "680", "송파구": "710",
    "강동구": "740",
}
SEOUL_GU = list(GU_CODE)

# KOSIS 공급표에서 합산할 기관 구분
SUPPLY_GROUPS = ("재가노인복지시설", "재가장기요양기관")


class DataError(Exception):
    """원본 자료 구조가 예상과 다를 때"""


# ------------------------------------------------------------------
# KOSIS 수요
# ------------------------------------------------------------------
def load_demand(path: Path) -> pd.DataFrame:
    """N009 → 자치구, 판정전체, 등급외, 인정자 (25행)"""
    df = pd.read_csv(path, encoding="euc-kr", dtype=str)
    df = df.loc[:, ~df.columns.str.startswith("Unnamed")]
    region_col = df.columns[0]
    value_col = next(c for c in df.columns if str(KOSIS_YEAR) in c)
    df[region_col] = df[region_col].str.strip()

    # '중구', '강서구'는 다른 시도에도 있으므로 이름이 아니라 파일 내 위치(연속 구간)로 서울을 찾음
    block = (df[region_col] != df[region_col].shift()).cumsum()
    order = df.groupby(block, sort=False)[region_col].first()
    names = order.tolist()
    if "서울" not in names:
        raise DataError("수요 자료에서 '서울' 구간을 찾지 못했습니다.")
    start = names.index("서울")
    seoul_blocks = order.index[start: start + 26]
    if names[start + 1: start + 26] != SEOUL_GU:
        raise DataError("수요 자료의 서울 자치구 순서가 예상과 다릅니다.")

    sel = df[block.isin(seoul_blocks)
             & (df["성별"] == "합계")
             & (df["자격별"] == "계")
             & (df["등급별"].isin(["계", "등급외"]))].copy()
    sel["값"] = pd.to_numeric(sel[value_col], errors="raise").astype(int)
    wide = sel.pivot_table(index=region_col, columns="등급별", values="값", aggfunc="sum")
    wide = wide.rename(columns={"계": "판정전체"}).reset_index().rename(columns={region_col: "자치구"})
    wide["인정자"] = wide["판정전체"] - wide["등급외"]

    total = wide[wide["자치구"] == "서울"].iloc[0]
    gu = wide[wide["자치구"].isin(SEOUL_GU)].copy()
    if int(gu["인정자"].sum()) != int(total["인정자"]):
        raise DataError("25개 자치구 인정자 합계가 서울 합계와 다릅니다.")
    return gu[["자치구", "판정전체", "등급외", "인정자"]]


# ------------------------------------------------------------------
# KOSIS 공급
# ------------------------------------------------------------------
def load_supply(path: Path) -> pd.DataFrame:
    """N021 → 자치구, 방문요양_기관수, 방문간호_기관수 (25행)"""
    raw = pd.read_csv(path, encoding="euc-kr", header=None, dtype=str)
    group_row, service_row, measure_row = raw.iloc[1], raw.iloc[2], raw.iloc[3]
    body = raw.iloc[4:].copy()
    body = body[body[0].str.strip() == "서울"]
    body[1] = body[1].str.strip()

    out = pd.DataFrame({"자치구": body[1].values})
    for service in SERVICES:
        cols = [c for c in raw.columns
                if group_row[c] in SUPPLY_GROUPS
                and service_row[c] == service
                and str(measure_row[c]).startswith("기관수")]
        if len(cols) != len(SUPPLY_GROUPS):
            raise DataError(f"공급 자료에서 {service} 기관수 열을 찾지 못했습니다: {cols}")
        values = body[cols].apply(pd.to_numeric, errors="raise").sum(axis=1)
        out[f"{service}_기관수"] = values.astype(int).values

    if sorted(out["자치구"]) != sorted(SEOUL_GU):
        raise DataError("공급 자료의 서울 자치구 목록이 25개 구와 다릅니다.")
    return out


def build_kosis(raw_dir: Path | None = None) -> pd.DataFrame:
    """수요·공급 결합 → 자치구 25행"""
    raw_dir = raw_dir or RAW_DIR
    demand_path = _find_one(raw_dir, DEMAND_PATTERN)
    supply_path = _find_one(raw_dir, SUPPLY_PATTERN)
    demand = load_demand(demand_path)
    supply = load_supply(supply_path)
    merged = demand.merge(supply, on="자치구", how="outer", validate="one_to_one", indicator=True)
    if not (merged["_merge"] == "both").all():
        bad = merged.loc[merged["_merge"] != "both", "자치구"].tolist()
        raise DataError(f"수요·공급 결합 실패 자치구: {bad}")
    merged = merged.drop(columns="_merge")
    merged.insert(1, "시군구코드", merged["자치구"].map(GU_CODE))
    merged.insert(2, "기준연도", KOSIS_YEAR)
    merged["_order"] = merged["자치구"].map(SEOUL_GU.index)
    return merged.sort_values("_order").drop(columns="_order").reset_index(drop=True)


def find_files(folder: Path, pattern: str) -> list[Path]:
    """파일명 한글 정규화(NFC/NFD) 차이와 관계없이 찾기 (macOS 에서 올린 파일은 NFD 일 수 있음)"""
    nfc = unicodedata.normalize("NFC", pattern)
    return sorted(f for f in folder.iterdir()
                  if fnmatch.fnmatch(unicodedata.normalize("NFC", f.name), nfc))


def _find_one(folder: Path, pattern: str) -> Path:
    files = find_files(folder, pattern)
    if len(files) != 1:
        raise FileNotFoundError(f"{folder}/{pattern} 파일이 1개가 아닙니다: {[f.name for f in files]}")
    return files[0]


# ------------------------------------------------------------------
# API 2026
# ------------------------------------------------------------------
def load_api(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    need = {"longTermAdminSym", "adminNm", "adminPttnCd", "자치구_변환", "서비스유형_분류"}
    missing = need - set(df.columns)
    if missing:
        raise DataError(f"API 자료에 필요한 열이 없습니다: {missing}")
    return df


def api_counts(api: pd.DataFrame) -> pd.DataFrame:
    """자치구×서비스 50행 기록 수 (없는 조합은 0)"""
    target = api[api["서비스유형_분류"].isin(SERVICES)]
    counts = target.groupby(["자치구_변환", "서비스유형_분류"]).size()
    full = pd.MultiIndex.from_product([SEOUL_GU, SERVICES], names=["자치구", "서비스"])
    return counts.reindex(full, fill_value=0).rename("API_기록수").reset_index()


# ------------------------------------------------------------------
# 로딩 (실패 시 샘플 대체)
# ------------------------------------------------------------------
@dataclass
class Dataset:
    kosis: pd.DataFrame
    api: pd.DataFrame
    api_collected_at: str | None
    sources: dict = field(default_factory=dict)


def load_dataset() -> Dataset:
    sources = {}

    # KOSIS: processed → raw 에서 재생성 → sample
    try:
        path = PROCESSED_DIR / KOSIS_FILE
        if path.exists():
            kosis = pd.read_csv(path, dtype={"시군구코드": str})
            sources["kosis"] = str(path.relative_to(ROOT))
        else:
            kosis = build_kosis()
            sources["kosis"] = "data/raw/kosis (원본에서 생성)"
    except Exception as e:  # noqa: BLE001 - 어떤 오류든 샘플로 대체
        log.warning("KOSIS 자료 로딩 실패, 샘플 사용: %s", e)
        kosis = pd.read_csv(SAMPLE_DIR / KOSIS_FILE, dtype={"시군구코드": str})
        sources["kosis"] = f"data/sample/{KOSIS_FILE} (대체)"

    # API: processed → sample
    try:
        api = load_api(PROCESSED_DIR / API_CLEAN_FILE)
        sources["api"] = f"data/processed/{API_CLEAN_FILE}"
    except Exception as e:  # noqa: BLE001
        log.warning("API 자료 로딩 실패, 샘플 사용: %s", e)
        api = load_api(SAMPLE_DIR / API_SAMPLE_FILE)
        sources["api"] = f"data/sample/{API_SAMPLE_FILE} (대체)"

    collected = None
    if "수집일시_KST" in api.columns and len(api):
        collected = str(api["수집일시_KST"].iloc[0])
    return Dataset(kosis=kosis, api=api, api_collected_at=collected, sources=sources)
