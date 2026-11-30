# final_project_API

## Data files

### API data

| File | Meaning |
|---|---|
| `data/raw/API_YYYYMMDD.csv` | Raw long-term-care institution API response for the collection date, with collection time and page number. |
| `data/processed/API_clean.csv` | Cleaned API records. Adds Seoul district names, service-type classification, and an analysis inclusion flag. |
| `data/raw/케어인사이트_API_정리_검증용_수정본.csv` | Earlier cleaned API CSV retained as a column-order and format reference; it is not the KOSIS source. |

`collect_api.py` writes new API files using the `API_` prefix. The checked-in
collection is `data/raw/API_20261130.csv`.

### KOSIS demand and supply sources

| File | Meaning |
|---|---|
| `data/raw/수요_시·군·구별_등급별_자격별_판정_현황(65세_이상)[명]_2025.csv` | KOSIS table `DT_35006_N009`, 2025 long-term-care eligibility determinations for people aged 65 or older. Eligible recipients are calculated as total determinations minus the `등급외` count. |
| `data/raw/공급_장기요양기관_2025_급여종류별.csv` | KOSIS table `DT_35006_N021`, 2025 long-term-care institution counts by district and benefit type. Visiting-care and visiting-nursing counts combine the `재가노인복지시설` and `재가장기요양기관` categories. |

The KOSIS source CSVs use EUC-KR encoding. Their 2025 Seoul totals match the
validation workbook: 163,110 eligible recipients, 2,667 visiting-care
institutions, and 147 visiting-nursing institutions.

### Reference and validation files

| File | Meaning |
|---|---|
| `data/raw/2025년 서울시 장기요양 수요·공급 통합 분석.xlsx` | Existing 2025 Seoul 25-district demand/supply summary and calculated indicators based on the KOSIS data. |
| `data/raw/L팀_케어인사이트_1127_건수검증표.xlsx` | Team validation workbook containing row-count checks, district-level KOSIS values, and API comparisons. |
| `data/raw/국민건강보험공단_장기요양기관 시설별 현황_20260610.xlsx` | Facility-level reference data including institution details, capacity, and staffing. |

The API collection is from 2026, while the KOSIS demand/supply data above are
from 2025. Keep their reference dates distinct when comparing counts.

Private working documents under `data/private/` are excluded from Git.