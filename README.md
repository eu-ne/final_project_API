# 케어인사이트: 서울시 장기요양 공급 수준 비교

> **팀 작업을 시작하기 전에는 [(중요)작업전_필수_확인.md](<(중요)작업전_필수_확인.md>)를 확인해주세요.** 브랜치와 PR을 사용하는 방법, 작업할 때 지켜야 할 사항이 들어 있습니다.

서울시 25개 자치구를 대상으로 장기요양 인정자 수와 방문요양·방문간호 기관 수를 비교하는 프로그램입니다. 신규 돌봄서비스 개설을 검토할 때 수요에 비해 기관 수가 적은 지역부터 살펴볼 수 있도록 표, 그래프, 지도를 제공합니다.

> 공급 부족 순위는 입지 후보를 찾기 위한 참고자료입니다. 실제 공급 부족이나 신규 기관 개설의 적합성, 수익성을 확정하는 결과는 아닙니다.

---
## 1. 이 프로그램이 하는 일

```
① 자료 모으기          ② 자료 합치기·계산          ③ 결과 보여주기
KOSIS 통계(2025)  →   자치구별 자료 결합      →   FastAPI 서버에서 결과 조회
공단 API(2026)        1,000명당 기관 수 계산       Streamlit에서 표·그래프·지도 표시
```

| 단계 | 담당 파일 | 결과물 |
|---|---|---|
| ① API 자료 수집 | `collect_api.py` | `data/raw/api/API_날짜.csv`, `data/processed/API_clean.csv` |
| ② 통계 결합·검증 | `build_data.py` | `data/processed/kosis_2025.csv`, `data/sample/` |
| ② 지표 계산 | `app/indicators.py` | 요청받은 자치구·서비스의 공급지표와 순위 |
| ③ 조회 서버 | `app/main.py` | `http://127.0.0.1:8000` |
| ③ 화면 연결 | `api_client.py` | 화면에서 서버를 부르는 함수 |
| ③ 조회 화면 | `streamlit_app.py` | `http://localhost:8501` |
| ③ 지도 그리기 | `app/map_visualization.py` | 자치구별 공급지표 지도 및 자료 검증 |
| ③ 지도 자료 | `data/geo/seoul_districts.geojson` | 서울시 25개 구의 이름과 경계 좌표 |
| (검증) 지도 기능 확인 | `tests/test_map_visualization.py` | 자치구 매칭, 결측값 및 지도 설정 테스트 |
| (분석) 기관 수 차이 확인 | `analysis/gap_check.py` | `data/processed/gap_*.csv`, `docs/2_case/gap_case.md` |

기존 폴더와 파일의 상세 설명은 [docs/폴더_파일_안내.md](docs/폴더_파일_안내.md)에서 확인할 수 있습니다.

### 제출·발표 관련 문서

| 문서 | 내용 |
|---|---|
| [docs/1_submission/requirements_final.md](docs/1_submission/requirements_final.md) | 수업 팀 프로젝트 요건정의서 최종본 및 변경 사항 |
| [docs/1_submission/validation_table_final.xlsx](docs/1_submission/validation_table_final.xlsx) | 팀 건수 검증표 (`08_최종변경` 시트에 변경 사항 정리) |
| [docs/1_submission/submission_check.md](docs/1_submission/submission_check.md) | 제출 전 확인할 항목과 실행 순서 |
| [docs/2_case/gap_case.md](docs/2_case/gap_case.md) | 영등포구·동작구 기관 수 차이 조사 |
| [docs/3_presentation/ppt_part.md](docs/3_presentation/ppt_part.md) | 팀 발표용 슬라이드 문구 및 실행 화면 |
| [prompts.md](prompts.md) | 팀원별 AI 프롬프트 기록 |
| [(중요)작업전_필수_확인.md](%28중요%29작업전_필수_확인.md) | 기존 팀 작업 규칙 |

위 문서는 수업 당시의 제출·발표 자료입니다. 이후 추가한 지도와 공급 부족 순위 기능은 아래 3장과 5장에서 설명합니다.

---
## 2. 처음 실행하기

### 2-1. 준비물

- Python 3.12 이상 (Windows에서 설치할 때 `Add python.exe to PATH`에 체크합니다.)
- Git
- VS Code (권장)
- GitHub Codespaces를 사용하면 브라우저에서도 작업할 수 있습니다.

### 2-2. 내려받기와 설치

VS Code에서 새 터미널을 열고 아래 명령어를 순서대로 입력합니다.

```bash
git clone https://github.com/eu-ne/final_project_API.git
cd final_project_API
```

지도 기능이 아직 개발 브랜치에 있는 동안에는 해당 브랜치로 이동해야 합니다.

```bash
git fetch origin
git switch --track origin/케어인사이트_지도_및_ui수정
```

이미 해당 브랜치가 로컬에 있다면 `git switch 케어인사이트_지도_및_ui수정`을 실행한 뒤 `git pull --ff-only`로 최신 내용을 받습니다. 지도 기능이 main에 병합된 이후에는 main에서도 실행할 수 있습니다.

가상환경을 만듭니다. 기존 가상환경이 있으면 새로 만들지 않아도 됩니다.

```bash
python -m venv .venv
```

사용 중인 터미널에 맞는 명령어로 가상환경을 켭니다.

```powershell
.\.venv\Scripts\Activate.ps1
```

```bash
source .venv/bin/activate       # macOS·Linux·Codespaces
```

필요한 패키지를 설치합니다. 지도에 사용하는 Plotly와 Shapely도 함께 설치됩니다.

```bash
python -m pip install -r requirements.txt
```

### 2-3. 실행 순서

| 순서 | 명령어 | 하는 일 | 정상이면 |
|---|---|---|---|
| 1 | `python build_data.py` | 통계 결합 후 검증표와 비교 | 검증 항목이 `[통과]`로 표시됨 |
| 2 | `python -m pytest -v` | 계산, 서버, 지도 및 예외 처리 확인 | 실패한 테스트가 없음 |
| 3 | `python -m uvicorn app.main:app --reload` | 조회 서버 실행 | `Application startup complete` |
| 4 | `http://127.0.0.1:8000/docs` 접속 | API 요청 직접 실행 | Swagger 화면이 열림 |
| 5 | 새 터미널에서 `python -m streamlit run streamlit_app.py` | 조회 화면 실행 | 표·그래프·지도가 표시됨 |

- 서버와 화면을 각각 실행하므로 새 터미널에서도 가상환경을 켭니다.
- 종료할 때는 실행 중인 터미널에서 `Ctrl + C`를 누릅니다.
- FastAPI를 실행하지 않아도 저장된 CSV를 이용해 화면을 볼 수 있습니다. 이 경우 사이드바에 서버 연결 실패와 CSV 직접 계산 안내가 표시됩니다.
- Codespaces에서는 PORTS 탭의 8501번 포트를 열어 Streamlit 화면을 확인합니다.

### 2-4. 인증키가 있을 때와 없을 때

| 상황 | 할 일 | 결과 |
|---|---|---|
| 인증키 없음 (기본) | 2-3의 순서대로 실행 | 저장소에 포함된 2026-11-30 수집 자료를 사용합니다. 키 없이 수집 코드를 실행해도 기존 정리본을 덮어쓰지 않습니다. |
| 인증키 있음 | `.env`에 키 입력 → `python collect_api.py` → 2-3 실행 | 기관 목록을 다시 수집해 `data/processed/API_clean.csv`를 만듭니다. 자세한 방법은 6장에 있습니다. |

> 조회 기능만 사용한다면 인증키를 발급받지 않아도 됩니다. 통계·기관 자료를 읽지 못할 때는 `data/sample/`의 샘플 자료를 사용하도록 구성되어 있습니다.

---
## 3. 데이터와 계산 방법

### 3-1. 사용하는 자료

| 자료 | 기준 시점 | 무엇을 쓰나 | 역할 |
|---|---|---|---|
| KOSIS 장기요양 판정 현황 (`DT_35006_N009`) | 2025년 | 65세 이상 인정자 수 | 수요를 나타내는 참고 수치 |
| KOSIS 급여종류별 장기요양기관 현황 (`DT_35006_N021`) | 2025년 | 방문요양·방문간호 기관 수 | 공급을 나타내는 참고 수치 |
| 국민건강보험공단 장기요양기관 검색 API | 2026-11-30 수집 | 기관명, 서비스 유형, 자치구 등 | 기관 목록 확인 |
| 서울시 자치구 경계 GeoJSON (seoul-maps) | 2013년 | 자치구 이름 및 경계 좌표 | 지도 그리기 |

### 3-2. 용어

- **인정자 수**: 장기요양 판정 결과 1~5등급 또는 인지지원등급을 받은 사람의 수입니다. 판정 전체에서 등급외를 빼서 구합니다.
- **서비스별 기관 수**: KOSIS의 `재가노인복지시설`과 `재가장기요양기관`에서 해당 서비스의 기관 수를 합한 값입니다.
- **API 기관 유형코드**: 방문요양은 `B01`, `C01`이며 방문간호는 `B05`, `C05`입니다.

### 3-3. 공급지표

```
인정자 1,000명당 기관 수 = 해당 서비스 기관 수 ÷ 인정자 수 × 1,000
```

**예시: 강동구 방문요양**

기관 123개 ÷ 인정자 7,203명 × 1,000 = **17.08개**입니다. 서울시 전체 값인 16.35개보다 0.73개 높습니다.

- **서울시 전체 값**은 자치구별 지표의 단순 평균이 아닙니다. 서울의 기관 수 합계를 인정자 수 합계로 나눈 뒤 1,000을 곱합니다.
- **공급 부족 순위**는 1,000명당 기관 수가 적은 구부터 정렬하며, 가장 적은 구가 1위입니다. 기관 수 자체가 아니라 인정자 수 대비 기관 수를 비교합니다.
- 지표가 같은 구는 같은 순위를 받습니다. 계산할 수 없는 값은 순위를 매기지 않고 뒤에 표시합니다.

### 3-4. 해석할 때 주의할 점

- 공급지표 계산에는 2025년 KOSIS 자료만 사용합니다. 2026년 API 기록 수는 비교용으로 따로 표시합니다.
- 기관 목록의 차이를 실제 신규 개설이나 폐업 건수로 바로 해석할 수는 없습니다. 조사 시점과 기관 집계 범위, 서비스 운영 여부가 다를 수 있기 때문입니다.
- 인정자 수는 해당 서비스의 실제 이용자 수가 아닙니다. 기관 수 역시 인력, 정원, 접근성 등을 반영하지 못합니다.
- 공급지표가 낮더라도 사업성이 높다고 단정할 수 없습니다. 신규 사업 후보를 찾기 위한 첫 번째 비교 기준으로 사용합니다.
- 지도 경계는 2013년 자료입니다. 통계 기준 연도와는 별개이며 최신 경계와의 일치 여부는 추가 확인이 필요합니다.

### 3-5. 검증 결과 (`build_data.py` 출력)

기존 팀 프로젝트에서 확인한 2025년 통계와 2026년 수집 자료의 검증 결과는 다음과 같습니다.

- 인정자: 25개 구 합계 163,110명 (판정 179,481명에서 등급외 16,371명을 뺀 값)
- 기관 수: 방문요양 2,667개, 방문간호 147개
- 25개 구의 인정자·방문요양·방문간호 수치를 `data/reference/L팀_케어인사이트_1127_건수검증표.xlsx`와 대조하여 일치함을 확인했습니다.
- 2026년 API 기록: 방문요양 2,687건, 방문간호 149건, 자치구 대응 실패 0건

자료를 새로 수집했다면 수집일과 건수를 다시 확인합니다. 지도 기능을 검증하는 방법은 5-2에 있습니다.

---
## 4. 서버 사용법 (FastAPI)

서버가 켜져 있으면 브라우저 주소창에서 직접 조회하거나 `/docs`에서 각 기능을 실행해 볼 수 있습니다.

| 주소 | 넣는 값 | 돌려주는 것 |
|---|---|---|
| `/health` | 없음 | 서버 상태와 사용 중인 자료 정보 |
| `/districts` | 없음 | 서울시 25개 자치구 |
| `/services` | 없음 | 방문요양, 방문간호 |
| `/indicator` | `district`, `service` | 선택한 구의 인정자·기관 수, 공급지표, 서울 대비 차이, 순위, API 기록 수 |
| `/ranking` | `service` | 25개 구를 1,000명당 기관 수가 적은 순으로 정렬한 결과 |
| `/compare` | `districts`(쉼표로 구분), `service` | 선택한 구들의 지표 비교 |
| `/institutions` | `district`, `service` | API 기관 목록(기관기호, 기관명, 유형코드, 지정일) |

**예시: 영등포구 방문요양 조회**

```
http://127.0.0.1:8000/indicator?district=영등포구&service=방문요양
```

```json
{
  "지표_기준": "KOSIS 2025년",
  "서울시_전체": {"인정자": 163110, "기관수": 2667, "천명당_기관수": 16.35},
  "결과": {
    "자치구": "영등포구", "인정자": 6076, "기관수": 120,
    "천명당_기관수": 19.75, "서울대비_차이": 3.4, "순위": 24,
    "API_2026_기록수": 98
  }
}
```

위 내용은 기존 수집 자료를 기준으로 응답의 주요 항목만 보여준 예시입니다. 순위는 2025년 CSV의 25개 구 공급지표를 오름차순으로 비교한 값입니다. 실제 응답에는 서비스 유형, 수집일시, 주의 사항, 비고 등의 항목도 포함됩니다.

### 잘못된 값을 넣었을 때

| 상황 | 결과 |
|---|---|
| 지원하지 않는 자치구·서비스 또는 필수 값 누락 | 입력 안내와 400 응답 (입력 검증 처리 기준) |
| 조회한 기관이 없음 | 결과가 없다는 메시지 표시 |
| 인정자 수가 0 | 공급지표 계산 불가 처리 |
| 처리 중 예상하지 못한 오류 | 오류 안내와 500 응답 |
| 통계·기관 자료 읽기 실패 | 샘플 자료로 대체하고 `/health`에서 사용 자료 확인 |

---
## 5. Streamlit 화면에서 서버 부르기

`api_client.py`에 있는 함수를 사용하면 화면 코드에서 API를 직접 호출하는 부분을 줄일 수 있습니다.

```python
import streamlit as st
from api_client import get_ranking, to_dataframe

res = get_ranking("방문요양")
if res.ok:
    st.dataframe(to_dataframe(res))
else:
    st.warning(res.message)
```

| 함수 | 같은 역할의 서버 주소 |
|---|---|
| `check_health()` | `/health` |
| `get_districts()` | `/districts` |
| `get_services()` | `/services` |
| `get_indicator(자치구, 서비스)` | `/indicator` |
| `get_ranking(서비스)` | `/ranking` |
| `get_compare([자치구, …], 서비스)` | `/compare` |
| `get_institutions(자치구, 서비스)` | `/institutions` |

서버 연결을 확인할 때는 터미널 하나에서 `python -m uvicorn app.main:app --reload`를 실행하고, 다른 터미널에서 `python api_client.py`를 실행합니다.

### 5-1. 지도에서 공급 수준 살펴보기

왼쪽 사이드바에서 자치구와 서비스 유형을 고릅니다. `자치구 비교` 탭에서 지도와 공급 부족 TOP 5를 나란히 볼 수 있습니다. 서비스 유형을 변경하면 해당 서비스의 공급지표로 지도와 그래프를 다시 그립니다.

| 화면 | 무엇을 보여주나 |
|---|---|
| 서울시 공급 부족 지역 지도 | 자치구별 1,000명당 기관 수를 색상으로 표시 |
| 지도 위 자치구 이름 | 각 구의 위치를 이름과 함께 확인 |
| 선택한 자치구 | 사이드바에서 고른 구의 경계선을 굵게 표시 |
| 공급 부족 TOP 5 | 공급지표가 낮은 지역 최대 5곳의 가로 막대그래프와 표 |
| 25개 자치구 전체 비교 | 전체 공급지표와 서울시 전체 값(점선) 비교 |
| 선택한 자치구 비교 | 사이드바에서 추가로 고른 자치구의 지표 비교 |

#### 지도 색상 읽는 법

- **붉은색**: 상대적으로 공급지표가 낮은 구
- **노란색 계열**: 표시 범위에서 중간 수준인 구
- **초록색**: 상대적으로 공급지표가 높은 구
- **회색**: 공급지표가 없거나 계산할 수 없는 구

색상은 선택한 서비스의 공급지표 범위에 따라 정해집니다. 다른 서비스에서 같은 색상이 나타나더라도 같은 기관 수를 의미하지는 않습니다.

기관 수가 0이고 인정자가 있는 구의 공급지표는 0입니다. 반면 계산할 수 없는 값은 0으로 바꾸지 않습니다. 결측값은 회색으로 따로 표시하고 TOP 5에서도 제외합니다.

#### 지도를 그리는 방법

`app/map_visualization.py`에서 GeoJSON을 읽고, 통계 자료의 `자치구`와 GeoJSON의 `properties.name`을 연결합니다.

- `validate_map_data()`로 두 자료의 구 개수, 중복 여부, 이름 일치 여부를 확인합니다.
- Plotly로 자치구별 공급지표를 색상에 연결합니다. 결측 지역은 별도의 지도 요소를 추가해 회색으로 그립니다.
- Shapely의 `representative_point()`로 자치구 내부에 위치하는 좌표를 구하고 이름을 표시합니다.
- 사이드바에서 선택한 자치구 이름을 `create_supply_map()`에 전달하여 경계선 두께를 다르게 설정합니다.
- 지도 파일을 찾지 못하거나 지도 검증·생성 과정에서 `ValueError`가 발생하면 안내 문구를 표시합니다. 이때 나머지 표와 그래프를 계속 볼 수 있도록 처리합니다.

### 5-2. 지도 기능이 맞게 동작하는지 확인하기

지도 관련 테스트만 실행하려면 다음 명령어를 입력합니다.

```bash
python -m pytest tests/test_map_visualization.py -v
```

| 확인하는 것 | 정상이면 |
|---|---|
| 정상 자료 | 25개 자치구 자료가 검증을 통과함 |
| 중복 자치구 | 중복된 이름을 발견하고 오류 처리 |
| 누락 자치구 | 25개가 아닌 경우 오류 처리 |
| 이름 불일치 | 지도와 통계 자료의 이름이 다르면 오류 처리 |
| 지도 객체 생성 | 25개 구의 이름과 공급지표가 입력값과 일치 |
| 결측값 색상 | 결측 지역에 회색(`#BDBDBD`) 설정 |
| 공급지표 0 | 결측값으로 분류하지 않음 |
| 선택 자치구 | 선택한 구 3.5px, 나머지 구 0.8px 경계선 설정 |

지도 테스트 8개가 통과한 것을 확인했습니다. 테스트에는 확인용 DataFrame을 사용하므로 원본 CSV는 수정되지 않습니다.

전체 테스트는 다음 명령어로 확인합니다.

```bash
python -m pytest -q
```

기존 48개 테스트에 지도 테스트 8개를 더하면 총 56개입니다. 실제 실행 결과의 `passed`와 `failed` 수를 확인합니다. 지도 객체의 설정값 검증은 브라우저에서 실제로 그려지는 결과까지 확인하는 것은 아니므로, 실행 화면도 함께 살펴봅니다.

---
## 6. API 자료를 새로 수집할 때 (선택)

기관 목록을 최신 자료로 바꾸고 싶을 때만 실행합니다.

1. [공공데이터포털](https://www.data.go.kr/data/15059029/openapi.do)에서 활용신청을 하고 일반 인증키(Decoding)를 확인합니다.
2. `.env.example`을 복사하여 `.env`를 생성합니다.

   ```powershell
   Copy-Item .env.example .env       # Windows PowerShell
   ```

   ```bash
   cp .env.example .env              # macOS·Linux·Codespaces
   ```

   `.env`에 인증키를 입력합니다.

   ```text
   SERVICE_KEY=디코딩키
   ```

   `.env`는 `.gitignore`의 추적 제외 대상입니다. 공유되는 `.env.example`에 실제 키를 넣지 않습니다.

3. `python collect_api.py`를 실행합니다.
   - 수집 원본은 `data/raw/api/API_날짜.csv`에 보관합니다. 같은 날짜 파일은 뒤에 `_2`, `_3` 등을 붙여 구분합니다.
   - 기관명 앞의 `+`는 Excel에서 수식으로 읽히지 않도록 정리할 때 제거합니다.
   - API 결과가 비어 있거나 `totalCount`보다 실제로 받은 건수가 적으면 수집 실패로 처리합니다.
   - 오류를 출력할 때 인증키는 `***`로 가립니다.
   - 인증키가 없거나 수집에 실패하면 아래 순서로 대체 자료를 사용합니다.

| 순서 | 대체 자료 | 언제 |
|---|---|---|
| 1 | `--fallback`으로 선택한 CSV | 직접 대체 파일을 지정한 경우 |
| 2 | `data/processed/API_clean.csv` | 기존 정리본이 있는 경우 |
| 3 | `data/raw/api/`의 가장 최근 원본 | 정리본이 없는 경우 |
| 4 | `data/sample/api_sample.csv` | 원본도 찾을 수 없는 경우 |

```bash
python collect_api.py --fallback data/raw/api/API_20261130.csv
```

위 명령어는 수집 실패 시 지정한 원본으로 정리본을 다시 만드는 예시입니다.

---
## 7. 분석: 자치구별 기관 수 차이 확인

2025년 통계와 2026년 API 기록을 비교했을 때 차이가 큰 영등포구(-22곳), 동작구(-12곳)를 기관 목록 단위로 추가 확인합니다.

```bash
python analysis/gap_check.py                # 영등포구, 동작구
python analysis/gap_check.py 강서구 성북구   # 비교할 구를 직접 지정
```

- 2026년 6월 공단 자료와 11월 API 자료를 비교하여 새로 포함된 기관과 빠진 기관을 구분합니다.
- 비교 결과는 `data/processed/gap_summary.csv`(25개 구, 세 시점 비교)와 `data/processed/gap_detail.csv`(지정한 구의 목록)에 저장합니다.
- 사례별 확인 내용은 [docs/2_case/gap_case.md](docs/2_case/gap_case.md)에 정리되어 있습니다.
- 목록에서 사라진 것만으로 실제 폐업이나 지정 취소라고 판단할 수 없습니다. 기관 자체의 폐업인지 특정 서비스 제공 중단인지 추가로 확인해야 합니다.

---
## 8. 자주 나는 오류

| 증상 | 원인 | 해결 |
|---|---|---|
| `python` 명령어를 찾지 못함 | PATH 설정 또는 설치 문제 | Python 설치 및 PATH 설정 확인 |
| Windows에서 가상환경 스크립트를 실행하지 못함 | PowerShell 실행 정책 | 실행 정책을 확인하거나 `.venv\Scripts\python.exe`를 직접 사용 |
| `No module named ...` | 가상환경 미활성화 또는 패키지 미설치 | 가상환경을 켜고 `python -m pip install -r requirements.txt` 실행 |
| FastAPI 연결 실패 | 조회 서버가 실행 중이 아님 | 다른 터미널에서 `python -m uvicorn app.main:app --reload` 실행 |
| 지도 파일을 찾을 수 없음 | GeoJSON 누락 또는 다른 브랜치 사용 | 현재 브랜치와 `data/geo/seoul_districts.geojson` 확인 |
| 지도와 통계 자료의 자치구가 일치하지 않음 | 이름 불일치, 누락 또는 중복 | 원본 자료를 확인하고 `python -m pytest tests/test_map_visualization.py -v` 실행 |
| Git에서 한글 파일명이 이스케이프 문자로 표시됨 | Git 출력 설정 | `git config --global core.quotepath false` |
| CSV를 Excel에서 열었을 때 `#NAME?` 표시 | `+`로 시작하는 기관명이 수식으로 인식됨 | pandas에서 자료를 읽고 Excel은 확인용으로 사용 |

---
## 9. 데이터 출처

- KOSIS 시군구별 등급별·자격별 판정 현황(65세 이상): https://kosis.kr/statHtml/statHtml.do?orgId=350&tblId=DT_35006_N009
- KOSIS 시군구별 급여종류별 장기요양기관 현황: https://kosis.kr/statHtml/statHtml.do?orgId=350&tblId=DT_35006_N021
- 국민건강보험공단 장기요양기관 검색 서비스(Open API): https://www.data.go.kr/data/15059029/openapi.do
- 국민건강보험공단 장기요양기관 시설별 현황(기관유형코드): https://www.data.go.kr/data/15124763/fileData.do
- 서울시 자치구 경계 자료(2013년): [southkorea/seoul-maps](https://github.com/southkorea/seoul-maps) — `kostat/2013/json/seoul_municipalities_geo_simple.json`
