"""
국민건강보험공단 장기요양기관 검색 API 수집 스크립트 (케어인사이트 L팀)

실행:  python collect_api.py
       python collect_api.py --fallback data/raw/api/API_20261130.csv   (실패 시 쓸 CSV 지정)
결과:  data/raw/api/API_YYYYMMDD.csv    (API 응답 그대로 + 수집정보)
       data/processed/API_clean.csv     (자치구 변환, 서비스 분류 추가)
       화면에 검증 결과 출력 (11/19 수집본 수치와 비교)

인증키가 없거나 호출이 실패하면 수집을 건너뛰고 아래 순서로 대체합니다.
  1) --fallback 으로 지정한 CSV  2) 기존 정리본 그대로 유지
  3) data/raw/api 의 가장 최근 원본  4) data/sample/api_sample.csv
"""

import argparse
import os
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote, quote_plus

import pandas as pd
import requests

# ------------------------------------------------------------------
# 1. 설정
# ------------------------------------------------------------------
# 국민건강보험공단 장기요양기관 검색 서비스 (공공데이터포털 15059029)
# 2026-11-30 수집에서 정상 응답(서울 6,090건) 확인. 'Seach'는 공단 오퍼레이션 이름 그대로임
BASE_URL = "https://apis.data.go.kr/B550928/searchLtcInsttService02"
OPERATION = "getLtcInsttSeachList02"
API_URL = f"{BASE_URL}/{OPERATION}"

SIDO_CD = "11"          # 서울
NUM_OF_ROWS = 100       # 한 페이지 건수 (11/19 수집본과 동일: 61페이지)
MAX_RETRY = 3           # 페이지별 재시도 횟수
TIMEOUT = 20            # 초

DATA_DIR = Path("data")
RAW_DIR = DATA_DIR / "raw" / "api"
PROCESSED_DIR = DATA_DIR / "processed"
SAMPLE_PATH = DATA_DIR / "sample" / "api_sample.csv"
REFERENCE_PATH = DATA_DIR / "reference" / "케어인사이트_API_정리_검증용_수정본.csv"

KST = timezone(timedelta(hours=9))

# API 원본 필드 (11/19 수집본과 같은 순서)
API_FIELDS = [
    "longTermAdminSym", "adminNm", "siDoCd", "siGunGuCd",
    "adminPttnCd", "longTermPeribRgtDt", "stpRptDt",
]

# 시군구코드 → 자치구 (검증표 04_코드대응표)
GU_MAP = {
    "110": "종로구", "140": "중구", "170": "용산구", "200": "성동구",
    "215": "광진구", "230": "동대문구", "260": "중랑구", "290": "성북구",
    "305": "강북구", "320": "도봉구", "350": "노원구", "380": "은평구",
    "410": "서대문구", "440": "마포구", "470": "양천구", "500": "강서구",
    "530": "구로구", "545": "금천구", "560": "영등포구", "590": "동작구",
    "620": "관악구", "650": "서초구", "680": "강남구", "710": "송파구",
    "740": "강동구",
}

# 기관유형코드 → 분석 서비스 (검증표 05_기관유형코드)
SERVICE_MAP = {
    "B01": "방문요양", "C01": "방문요양",
    "B05": "방문간호", "C05": "방문간호",
}

# 기존 정리 CSV(11/19)와 같은 열 순서
RAW_COLUMNS = API_FIELDS + ["수집일시_KST", "API_페이지"]
CLEAN_COLUMNS = RAW_COLUMNS + ["자치구_변환", "서비스유형_분류", "결합대상"]

# 기존 CSV 저장 형식: UTF-8(BOM 없음), 줄바꿈 CRLF
CSV_OPTIONS = {"index": False, "encoding": "utf-8", "lineterminator": "\r\n"}

# 11/19 수집본 기준값 (비교용)
BASELINE_1119 = {
    "전체 행": 6090, "고유 기관기호": 3881, "조합 중복": 0,
    "매핑 실패": 0, "방문요양": 2687, "방문간호": 149,
}


class ApiError(Exception):
    """API 응답이 정상이 아닐 때"""


# ------------------------------------------------------------------
# 2. API 호출
# ------------------------------------------------------------------
def get_service_key() -> str | None:
    """Codespaces secrets 또는 .env 에서 인증키를 읽음

    - utf-8-sig: 윈도우 메모장이 파일 맨 앞에 붙이는 BOM 문자를 무시
    - 'SERVICE_KEY = 키'처럼 = 앞뒤에 띄어쓰기가 있어도 읽음
    - 주석(#)과 빈 줄은 건너뜀, 따옴표로 감싼 키도 읽음
    """
    key = (os.getenv("SERVICE_KEY") or "").strip()
    env_path = Path(".env")
    if not key and env_path.exists():
        for line in env_path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            if name.strip() == "SERVICE_KEY":
                key = value.strip().strip('"').strip("'")
    return key or None


def hide_key(message: object, key: str | None) -> str:
    """오류 메시지에 들어간 인증키를 '***'로 가림 (화면·캡처로 키가 새는 것 방지)"""
    text = str(message)
    if key:
        text = text.replace(key, "***")
        text = text.replace(quote(key, safe=""), "***")   # 주소에 들어갈 때 바뀐 모양
        text = text.replace(quote_plus(key), "***")
    return text


def parse_xml(text: str) -> tuple[list[dict], int]:
    """XML 응답 → (item 목록, totalCount). 오류 응답이면 ApiError"""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise ApiError(f"XML 해석 실패: {text[:200]}") from e

    # 인증키 오류 등은 이 형식으로 옴
    reason = root.findtext(".//returnReasonCode")
    if reason and reason != "00":
        raise ApiError(f"API 오류 {reason}: {root.findtext('.//returnAuthMsg') or root.findtext('.//errMsg')}")

    code = root.findtext(".//resultCode")
    if code is not None and code not in ("00", "0"):
        raise ApiError(f"API 오류 {code}: {root.findtext('.//resultMsg')}")

    total = int(root.findtext(".//totalCount") or 0)
    items = []
    for item in root.iter("item"):
        items.append({f: (item.findtext(f) or "").strip() for f in API_FIELDS})
    return items, total


def fetch_page(key: str, page: int) -> tuple[list[dict], int]:
    """한 페이지 호출. 네트워크 오류는 MAX_RETRY 만큼 재시도"""
    params = {
        "serviceKey": key,     # 반드시 '디코딩' 키를 넣을 것
        "pageNo": page,
        "numOfRows": NUM_OF_ROWS,
        "siDoCd": SIDO_CD,
    }
    last_err = None
    for attempt in range(1, MAX_RETRY + 1):
        try:
            res = requests.get(API_URL, params=params, timeout=TIMEOUT)
            res.raise_for_status()
            return parse_xml(res.text)
        except (requests.RequestException, ApiError) as e:
            last_err = hide_key(e, key)
            print(f"  {page}페이지 {attempt}회 실패: {last_err}")
            time.sleep(2 * attempt)
    raise ApiError(f"{page}페이지 호출 최종 실패: {last_err}")


def collect_all(key: str) -> pd.DataFrame:
    """서울 전체 페이지 수집"""
    collected_at = datetime.now(KST).isoformat(timespec="seconds")
    rows, page, total = [], 1, None

    while True:
        items, total_count = fetch_page(key, page)
        if total is None:
            total = total_count
            print(f"totalCount = {total}")
        if not items:
            break
        for it in items:
            it["수집일시_KST"] = collected_at
            it["API_페이지"] = str(page)
        rows.extend(items)
        print(f"  {page}페이지: {len(items)}건 (누적 {len(rows)})")
        if len(rows) >= total:
            break
        page += 1
        time.sleep(0.3)

    # 0건이거나 일부만 받았으면 실패로 보고, 기존 정리본을 덮어쓰지 않음
    if not rows:
        raise ApiError("받은 자료가 0건입니다. 기존 자료를 유지합니다.")
    if len(rows) != total:
        raise ApiError(f"받은 건수 {len(rows)} ≠ totalCount {total}. 일부만 받아 저장하지 않습니다.")
    return pd.DataFrame(rows, columns=RAW_COLUMNS, dtype=str)


# ------------------------------------------------------------------
# 3. 정리 (엑셀 없이 pandas 에서만 처리)
# ------------------------------------------------------------------
def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for c in API_FIELDS:
        df[c] = df[c].astype(str).str.strip()

    # 팀 결정: 기관명 앞 '+' 제거 (엑셀 수식 오인 방지). README 에 기록할 것
    df["adminNm"] = df["adminNm"].str.lstrip("+").str.strip()

    df["자치구_변환"] = df["siGunGuCd"].map(GU_MAP)
    df["서비스유형_분류"] = df["adminPttnCd"].map(SERVICE_MAP).fillna("기타")
    df["결합대상"] = df["서비스유형_분류"].ne("기타").map({True: "Y", False: "N"})
    return df[CLEAN_COLUMNS]


def check_format(df: pd.DataFrame) -> None:
    """기존 정리 CSV와 열 이름·순서·값 형식이 같은지 확인"""
    print("\n=== 서식 점검 ===")
    if REFERENCE_PATH.exists():
        ref = pd.read_csv(REFERENCE_PATH, dtype=str, keep_default_na=False, nrows=5)
        same = list(ref.columns) == list(df.columns)
        print(f"열 이름·순서 기존과 동일: {same}")
        if not same:
            print(f"  기존: {list(ref.columns)}\n  이번: {list(df.columns)}")
    else:
        print(f"(기존 CSV 없음: {REFERENCE_PATH} → 열 순서는 코드 기준으로만 점검)")
    checks = {
        "날짜 8자리(YYYYMMDD)": df["longTermPeribRgtDt"].str.fullmatch(r"\d{8}").all()
                               and df["stpRptDt"].str.fullmatch(r"\d{8}").all(),
        "시도코드 모두 11": (df["siDoCd"] == "11").all(),
        "기관기호 11자리": df["longTermAdminSym"].str.fullmatch(r"\d{11}").all(),
        "'+'로 시작하는 기관명 없음": not df["adminNm"].str.startswith("+").any(),
    }
    for k, v in checks.items():
        print(f"{k}: {bool(v)}")


def validate(df: pd.DataFrame) -> dict:
    """검증표(01_건수검증표)와 같은 항목 계산"""
    result = {
        "전체 행": len(df),
        "고유 기관기호": df["longTermAdminSym"].nunique(),
        "조합 중복": int(df.duplicated(["longTermAdminSym", "adminPttnCd"]).sum()),
        "필수항목 빈칸": int((df[["longTermAdminSym", "adminPttnCd", "siDoCd", "siGunGuCd"]] == "").any(axis=1).sum()),
        "매핑 실패": int(df["자치구_변환"].isna().sum()),
        "자치구 수": df["자치구_변환"].nunique(),
        "방문요양": int((df["서비스유형_분류"] == "방문요양").sum()),
        "방문간호": int((df["서비스유형_분류"] == "방문간호").sum()),
    }
    print("\n=== 검증 결과 (이번 수집 vs 11/19) ===")
    for k, v in result.items():
        base = BASELINE_1119.get(k)
        diff = "" if base is None else f"  (11/19: {base}, 차이 {v - base:+d})"
        print(f"{k:10s}: {v}{diff}")

    unmapped = sorted(df.loc[df["자치구_변환"].isna(), "siGunGuCd"].unique())
    if unmapped:
        print(f"[주의] 대응표에 없는 시군구코드: {unmapped}")
    return result


# ------------------------------------------------------------------
# 4. 실행
# ------------------------------------------------------------------
def load_sample() -> pd.DataFrame:
    if not SAMPLE_PATH.exists():
        sys.exit(f"샘플 파일이 없습니다: {SAMPLE_PATH}")
    print(f"샘플 데이터 사용: {SAMPLE_PATH}")
    return pd.read_csv(SAMPLE_PATH, dtype=str, keep_default_na=False)


def save_raw_snapshot(raw: pd.DataFrame, collected_date: str) -> Path:
    """기존 수집본을 덮어쓰지 않고 날짜별 원본을 저장"""
    suffix = 1
    while True:
        stem = f"API_{collected_date}" if suffix == 1 else f"API_{collected_date}_{suffix}"
        path = RAW_DIR / f"{stem}.csv"
        try:
            with path.open("x", encoding=CSV_OPTIONS["encoding"], newline="") as output:
                raw.to_csv(
                    output,
                    index=CSV_OPTIONS["index"],
                    lineterminator=CSV_OPTIONS["lineterminator"],
                )
            return path
        except FileExistsError:
            suffix += 1


def latest_raw_snapshot() -> Path | None:
    """data/raw/api 의 가장 최근 수집 원본 (API_날짜.csv, API_날짜_2.csv ... 중 마지막)"""
    files = sorted(RAW_DIR.glob("API_*.csv"))
    return files[-1] if files else None


def build_clean_from(raw_path: Path, out: Path) -> None:
    """저장해 둔 원본 CSV로 정리본을 다시 만듦"""
    raw = pd.read_csv(raw_path, dtype=str, keep_default_na=False)
    df = clean(raw)
    validate(df)
    check_format(df)
    df.to_csv(out, **CSV_OPTIONS)
    print(f"\n정리본 저장: {out} ({len(df)}행, 원본: {raw_path})")


def use_fallback(out: Path, fallback: Path | None) -> None:
    """수집하지 못했을 때 쓸 자료를 고름

    1. --fallback 으로 지정한 CSV가 있으면 그 파일로 정리본을 다시 만듦
    2. 지정하지 않았고 기존 정리본이 있으면 그대로 둠 (아무것도 바꾸지 않음)
    3. 정리본이 없으면 data/raw/api 의 가장 최근 원본으로 만듦
    4. 원본도 없으면 data/sample 샘플로 만듦
    """
    if fallback is not None:
        if not fallback.exists():
            sys.exit(f"지정한 파일이 없습니다: {fallback}")
        print(f"지정한 파일로 진행합니다: {fallback}")
        build_clean_from(fallback, out)
        return
    if out.exists():
        rows = len(pd.read_csv(out, dtype=str, keep_default_na=False))
        print(f"기존 정리본을 그대로 사용합니다: {out} ({rows}행). 파일은 바꾸지 않았습니다.")
        return
    latest = latest_raw_snapshot()
    if latest is not None:
        print(f"기존 정리본이 없어 가장 최근 원본으로 만듭니다: {latest}")
        build_clean_from(latest, out)
        return
    print(f"원본도 없어 샘플로 만듭니다: {SAMPLE_PATH}")
    df = clean(load_sample())
    df.to_csv(out, **CSV_OPTIONS)
    print(f"정리본 저장(샘플): {out} ({len(df)}행)")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="장기요양기관 API 수집")
    parser.add_argument(
        "--fallback", type=Path, default=None,
        help="수집에 실패하면 쓸 CSV 경로 (예: data/raw/api/API_20261130.csv)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    out = PROCESSED_DIR / "API_clean.csv"

    # 인증키가 없거나 수집에 실패하면 기존 자료를 덮어쓰지 않음
    key = get_service_key()
    if not key:
        print("[안내] SERVICE_KEY 가 없어 API 수집을 건너뜁니다.")
        use_fallback(out, args.fallback)
        return
    try:
        raw = collect_all(key)
    except ApiError as e:
        print(f"[안내] API 호출에 실패해 수집을 건너뜁니다. ({e})")
        use_fallback(out, args.fallback)
        return

    today = datetime.now(KST).strftime("%Y%m%d")
    raw_path = save_raw_snapshot(raw, today)
    print(f"원본 저장: {raw_path}")

    df = clean(raw)
    validate(df)
    check_format(df)

    df.to_csv(out, **CSV_OPTIONS)
    print(f"\n정리본 저장: {out}")


if __name__ == "__main__":
    main()
