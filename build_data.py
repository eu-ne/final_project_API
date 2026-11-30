"""
KOSIS 원본 → 결합 CSV 생성, 샘플 데이터 생성, 검증표와 대조

실행:  python build_data.py
결과:  data/processed/kosis_2025.csv   (25개 구 인정자·방문요양·방문간호 기관 수)
       data/sample/kosis_2025.csv      (위와 동일, 샘플 실행용)
       data/sample/api_sample.csv      (API 정리본 중 2개 구만)
       화면에 검증 결과 출력 (하나라도 실패하면 종료 코드 1)
"""

import sys

import pandas as pd

from app.indicators import get_ranking, seoul_level
from app.pipeline import (API_CLEAN_FILE, API_SAMPLE_FILE, KOSIS_FILE, PROCESSED_DIR,
                          REFERENCE_DIR, SAMPLE_DIR, Dataset, api_counts, build_kosis,
                          find_files, load_api)

SAMPLE_GU = ["영등포구", "동작구"]   # 발표 사례로 쓸 차이 큰 구
CHECK_XLSX_NAME = "L팀_케어인사이트_1127_건수검증표.xlsx"
CSV_OPTIONS = {"index": False, "encoding": "utf-8", "lineterminator": "\r\n"}

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))


def main() -> None:
    # 1. KOSIS 결합
    kosis = build_kosis()
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    kosis.to_csv(PROCESSED_DIR / KOSIS_FILE, **CSV_OPTIONS)
    kosis.to_csv(SAMPLE_DIR / KOSIS_FILE, **CSV_OPTIONS)

    # 2. API 정리본, 샘플
    api = load_api(PROCESSED_DIR / API_CLEAN_FILE)
    sample = api[api["자치구_변환"].isin(SAMPLE_GU)]
    sample.to_csv(SAMPLE_DIR / API_SAMPLE_FILE, **CSV_OPTIONS)

    ds = Dataset(kosis=kosis, api=api, api_collected_at=api["수집일시_KST"].iloc[0])

    # 3. 검증표(11/27)와 같은 항목
    check("자치구 25개", len(kosis) == 25, f"{len(kosis)}개")
    check("인정자 합계 163,110", kosis["인정자"].sum() == 163110, f"{kosis['인정자'].sum():,}")
    check("판정전체 179,481 − 등급외 16,371",
          (kosis["판정전체"].sum(), kosis["등급외"].sum()) == (179481, 16371),
          f"{kosis['판정전체'].sum():,} − {kosis['등급외'].sum():,}")
    check("방문요양 기관 2,667", kosis["방문요양_기관수"].sum() == 2667, f"{kosis['방문요양_기관수'].sum():,}")
    check("방문간호 기관 147", kosis["방문간호_기관수"].sum() == 147, f"{kosis['방문간호_기관수'].sum():,}")

    seoul_care = seoul_level(ds, "방문요양")["천명당_기관수"]
    seoul_nurse = seoul_level(ds, "방문간호")["천명당_기관수"]
    check("서울 방문요양 16.35", seoul_care == 16.35, str(seoul_care))
    check("서울 방문간호 0.90", seoul_nurse == 0.90, str(seoul_nurse))

    counts = api_counts(api)
    check("API 자치구×서비스 50키", len(counts) == 50, f"{len(counts)}키")
    check("API 방문요양 2,687", counts.loc[counts["서비스"] == "방문요양", "API_기록수"].sum() == 2687)
    check("API 방문간호 149", counts.loc[counts["서비스"] == "방문간호", "API_기록수"].sum() == 149)
    check("API 매핑 실패 0", (api["자치구_변환"] == "").sum() == 0)

    # 손계산 (06_손계산 시트)
    care = {r["자치구"]: r for r in get_ranking(ds, "방문요양")["결과"]}
    nurse = {r["자치구"]: r for r in get_ranking(ds, "방문간호")["결과"]}
    check("손계산 강동구 방문요양 17.08", care["강동구"]["천명당_기관수"] == 17.08)
    check("손계산 강동구 방문간호 0.56", nurse["강동구"]["천명당_기관수"] == 0.56)
    check("손계산 종로구 방문요양 14.35", care["종로구"]["천명당_기관수"] == 14.35)
    check("광진구 방문간호 0개 → 0.0 (계산 불가 아님)",
          nurse["광진구"]["천명당_기관수"] == 0.0 and nurse["광진구"]["비고"] is None)

    # 4. 검증표 엑셀의 25개 구 수치와 행 단위 대조
    found = find_files(REFERENCE_DIR, CHECK_XLSX_NAME)
    if found:
        ref = pd.read_excel(found[0], sheet_name="02_자치구25개")
        m = kosis.merge(ref, on="자치구", how="left")
        cols = [("인정자", "인정자25"), ("방문요양_기관수", "요양25"), ("방문간호_기관수", "간호25")]
        bad = [(r["자치구"], a) for _, r in m.iterrows() for a, b in cols if r[a] != r[b]]
        check("검증표 02_자치구25개 KOSIS 수치 일치", not bad, str(bad[:5]) if bad else "25개 구 × 3항목")
        cnt = counts.pivot(index="자치구", columns="서비스", values="API_기록수").reset_index()
        m2 = cnt.merge(ref, on="자치구")
        bad2 = m2[(m2["방문요양"] != m2["API 요양26"]) | (m2["방문간호"] != m2["API 간호26"])]
        check("검증표 02_자치구25개 API 수치 일치", bad2.empty, ", ".join(bad2["자치구"]) or "25개 구 × 2항목")
    else:
        check("검증표 엑셀 대조", False, f"{CHECK_XLSX_NAME} 없음")

    # 5. 출력
    print("\n=== 데이터 검증 ===")
    for name, ok, detail in results:
        print(f"[{'통과' if ok else '실패'}] {name}" + (f"  ({detail})" if detail else ""))
    print(f"\n저장: data/processed/{KOSIS_FILE}, data/sample/{KOSIS_FILE}, "
          f"data/sample/{API_SAMPLE_FILE} ({len(sample)}행, {', '.join(SAMPLE_GU)})")

    if not all(ok for _, ok, _ in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
