# 케어인사이트: 서울시 장기요양 공급 수준 비교

> **작업하기 전에 [(중요)작업전_필수_확인.md](<(중요)작업전_필수_확인.md>)를 먼저 읽어주세요.** 브랜치·PR 규칙과 하면 안 되는 것이 정리돼 있습니다.

서울시 25개 자치구에서 **장기요양이 필요한 어르신 수에 비해 방문요양·방문간호 기관이 얼마나 있는지**를 비교하는 프로그램입니다.
신규 돌봄서비스 개설을 검토할 때 "추가로 살펴볼 지역"을 고르는 참고자료로 쓰는 것이 목적입니다.

> 이 결과는 **입지 후보를 비교하기 위한 참고자료**입니다. 공급이 부족하다거나 개설에 적합하다고 확정하는 순위가 아닙니다.

---

## 1. 이 프로그램이 하는 일

```
① 자료 모으기          ② 자료 합치기·계산          ③ 결과 보여주기
KOSIS 통계(2025)  →   자치구별로 합치고        →   FastAPI 서버가 조회 결과 제공
공단 API(2026)        1,000명당 기관 수 계산       Streamlit 화면이 표·그래프로 표시
```

| 단계 | 담당 파일 | 결과물 |
|---|---|---|
| ① API 자료 수집 | `collect_api.py` | `data/raw/api/API_날짜.csv`, `data/processed/API_clean.csv` |
| ② 통계 결합·검증 | `build_data.py` | `data/processed/kosis_2025.csv`, `data/sample/` |
| ② 지표 계산 | `app/indicators.py` | (서버가 요청받을 때마다 계산) |
| ③ 조회 서버 | `app/main.py` | `http://127.0.0.1:8000` |
| ③ 화면 연결 | `api_client.py` | Streamlit에서 부르는 함수 |
| ③ 조회 화면 | `streamlit_app.py` | `http://localhost:8501` |
| (분석) 기관 수 차이 확인 | `analysis/gap_check.py` | `data/processed/gap_*.csv`, `docs/2_case/gap_case.md` |

폴더와 파일 하나하나에 대한 설명은 **[docs/폴더_파일_안내.md](docs/폴더_파일_안내.md)** 에 따로 정리했습니다.

### 제출·발표 관련 문서

| 문서 | 내용 |
|---|---|
| [docs/1_submission/requirements_final.md](docs/1_submission/requirements_final.md) | 요건정의서 최종본 (피드백·변경 기준 반영, 변경 내역 포함) |
| [docs/1_submission/validation_table_final.xlsx](docs/1_submission/validation_table_final.xlsx) | 건수 검증표 최종본 (바뀐 내용은 `08_최종변경` 시트) |
| [docs/1_submission/submission_check.md](docs/1_submission/submission_check.md) | 최종 제출 점검표와 실행 확인 순서 |
| [docs/2_case/gap_case.md](docs/2_case/gap_case.md) | 영등포구·동작구 기관 수 차이 확인 (피드백 2번) |
| [docs/3_presentation/ppt_part.md](docs/3_presentation/ppt_part.md) | 발표 PPT 재료 (팀 공용, 파트별 슬라이드 문구와 실행 캡처) |
| [prompts.md](prompts.md) | AI 프롬프트 기록 (팀원별) |
| [(중요)작업전_필수_확인.md](%28중요%29작업전_필수_확인.md) | 팀 작업 규칙 (브랜치, PR, 금지 사항) |

---

## 2. 처음 실행하기

### 2-1. 준비물
- Python 3.12 이상 (Windows는 설치할 때 **"Add python.exe to PATH"** 체크)
- Git
- VS Code (권장)

### 2-2. 내려받기와 설치
VS Code 터미널(메뉴 → 터미널 → 새 터미널)에서 한 줄씩 입력합니다.

```bash
git clone https://github.com/eu-ne/final_project_API.git
cd final_project_API

python -m venv .venv
```

가상환경 켜기 (운영체제에 맞는 한 줄만 입력)
```bash
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Mac
```

패키지 설치
```bash
pip install -r requirements.txt
```

### 2-3. 실행 순서

| 순서 | 명령어 | 하는 일 | 정상이면 |
|---|---|---|---|
| 1 | `python build_data.py` | 통계 자료를 합치고 검증표 숫자와 비교 | 모든 줄이 `[통과]` |
| 2 | `python -m pytest -v` | 계산과 예외 처리가 맞게 동작하는지 자동 확인 | `failed` 0개 |
| 3 | `uvicorn app.main:app --reload` | 조회 서버 켜기 | `Application startup complete` |
| 4 | 브라우저에서 `http://127.0.0.1:8000/docs` | 서버 기능을 직접 눌러보기 | 주소 목록 화면이 열림 |
| 5 | **새 터미널**에서 `streamlit run streamlit_app.py` | 조회 화면 켜기 | 브라우저에 화면이 열리고 왼쪽에 "FastAPI 서버 연결됨" |

- 서버를 끄려면 터미널에서 `Ctrl + C`를 누릅니다.
- 5번의 새 터미널에서도 가상환경을 먼저 켜야 합니다.
- 서버(3번)를 켜지 않고 화면만 켜도 됩니다. 이때는 왼쪽에 "저장된 CSV로 직접 계산" 안내가 나오고 결과는 같습니다.

### 2-4. 인증키가 있을 때와 없을 때

| 상황 | 할 일 | 결과 |
|---|---|---|
| **인증키 없음 (기본)** | 위 2-3 순서 그대로 실행 | 저장소에 들어 있는 11/30 수집 자료로 실행됩니다. `python collect_api.py`를 실행해도 기존 자료를 덮어쓰지 않습니다. |
| **인증키 있음** | `.env.example`을 복사해 `.env`를 만들고 키 입력 → `python collect_api.py` → 2-3 순서 실행 | API에서 최신 기관 목록을 다시 받아 `data/processed/API_clean.csv`를 새로 만듭니다. 자세한 내용은 6장 |

> **인증키가 없어도 됩니다.** 필요한 자료가 이미 저장소에 들어 있고, 파일을 못 찾으면 `data/sample`의 샘플 자료로 자동 대체합니다.

---

## 3. 데이터와 계산 방법

### 3-1. 사용하는 자료

| 자료 | 기준 시점 | 무엇을 쓰나 | 역할 |
|---|---|---|---|
| KOSIS 장기요양 판정 현황 (`DT_35006_N009`) | 2025년 | 65세 이상 장기요양 **인정자 수** | 수요 |
| KOSIS 급여종류별 장기요양기관 현황 (`DT_35006_N021`) | 2025년 | 방문요양·방문간호 **기관 수** | 공급 |
| 국민건강보험공단 장기요양기관 검색 API | 2026-11-30 수집 | 기관 목록(기관명, 유형, 자치구) | 최신 기관 조회 |

### 3-2. 용어
- **인정자 수**: 장기요양 판정을 받은 사람 중 1~5등급과 인지지원등급을 받은 사람입니다. `판정 전체 − 등급외`로 계산합니다.
- **방문요양 기관 수**: KOSIS 표의 `재가노인복지시설` 방문요양 + `재가장기요양기관` 방문요양입니다. 방문간호도 같은 방식으로 셉니다.
- **API 기관 유형코드**: 방문요양은 `B01`, `C01`, 방문간호는 `B05`, `C05`입니다(국민건강보험공단 공식 코드표 기준).

### 3-3. 공급지표

```
인정자 1,000명당 기관 수 = 해당 서비스 기관 수 ÷ 인정자 수 × 1,000
```

**예시: 강동구 방문요양**
기관 123개 ÷ 인정자 7,203명 × 1,000 = **17.08**
서울시 전체(16.35)보다 0.73 높습니다.

- **서울시 전체 값**은 25개 구의 값을 평균 낸 것이 아니라, `서울 전체 기관 수 ÷ 서울 전체 인정자 수 × 1,000`입니다.
- **순위**는 1,000명당 기관 수가 많은 구가 1위입니다. 공급이 상대적으로 많다는 뜻일 뿐, 좋거나 나쁘다는 뜻은 아닙니다.

### 3-4. 해석할 때 주의할 점
- **기준 연도가 다릅니다.** 지표는 KOSIS 2025년 자료로만 계산합니다. API 2026년 기관 수는 따로 보여줄 뿐 지표 계산에 섞지 않습니다.
- **두 연도의 기관 수 차이는 증감 확정치가 아닙니다.** 집계 기준일, 집계 범위, 영업 여부 정의가 다를 수 있습니다.
- **인정자 수 ≠ 실제 이용자 수**이고, 기관 수만으로는 정원·종사자·접근성·사업성을 판단할 수 없습니다.

### 3-5. 검증 결과 (`build_data.py` 출력)
- 25개 구 인정자 합계 **163,110명** = 서울 합계 (판정 179,481 − 등급외 16,371)
- 방문요양 기관 **2,667개**, 방문간호 기관 **147개**
- 25개 구 × 인정자·방문요양·방문간호 수치가 팀 검증표(`data/reference/L팀_케어인사이트_1127_건수검증표.xlsx`)와 모두 일치
- API 2026: 방문요양 2,687건, 방문간호 149건, 자치구 대응 실패 0건

---

## 4. 서버 사용법 (FastAPI)

서버를 켠 상태에서 브라우저 주소창에 아래 주소를 입력하거나, `/docs` 화면에서 직접 눌러볼 수 있습니다.

| 주소 | 넣는 값 | 돌려주는 것 |
|---|---|---|
| `/health` | 없음 | 서버 상태, 어떤 자료 파일을 쓰고 있는지 |
| `/districts` | 없음 | 25개 자치구 이름 |
| `/services` | 없음 | `방문요양`, `방문간호` |
| `/indicator` | `district`, `service` | 한 구의 인정자 수, 기관 수, 1,000명당 기관 수, 서울 대비 차이, 순위, API 2026 기관 수 |
| `/ranking` | `service` | 25개 구를 1,000명당 기관 수 순으로 정렬 |
| `/compare` | `districts`(쉼표로 구분), `service` | 고른 구끼리 비교 |
| `/institutions` | `district`, `service` | 2026 API 기관 목록(기관기호, 기관명, 유형코드, 지정일) |

**예시**
```
http://127.0.0.1:8000/indicator?district=영등포구&service=방문요양
```
```json
{
  "지표_기준": "KOSIS 2025년",
  "서울시_전체": {"인정자": 163110, "기관수": 2667, "천명당_기관수": 16.35},
  "결과": {
    "자치구": "영등포구", "인정자": 6076, "기관수": 120,
    "천명당_기관수": 19.75, "서울대비_차이": 3.4, "순위": 2,
    "API_2026_기록수": 98
  }
}
```

### 잘못된 값을 넣었을 때

| 상황 | 결과 |
|---|---|
| 없는 자치구·서비스를 넣거나 값을 비워둠 | 안내 메시지와 함께 400 응답. 서버는 멈추지 않음 |
| 조회 결과가 0건 | `"해당 조건의 조회 결과가 없습니다"` |
| 인정자 수가 0 | 0으로 나누지 않고 `"계산 불가"` 표시 |
| 예상하지 못한 오류 | 안내 메시지와 함께 500 응답 |
| 자료 파일이 없거나 읽기 실패 | `data/sample` 자료로 대체하고 `/health`에 표시 |

---

## 5. Streamlit 화면에서 서버 부르기

`api_client.py`의 함수를 쓰면 서버 주소나 오류 처리를 따로 신경 쓰지 않아도 됩니다.

```python
import streamlit as st
from api_client import get_ranking, get_indicator, to_dataframe

res = get_ranking("방문요양")
if res.ok:
    st.dataframe(to_dataframe(res))      # 표
else:
    st.warning(res.message)              # 서버가 꺼져 있거나 입력이 잘못되면 안내 문구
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

서버와 연결되는지 확인하려면 터미널 2개를 열고
1번 터미널에서 `uvicorn app.main:app --reload`, 2번 터미널에서 `python api_client.py`를 실행합니다.

---

## 6. API 자료를 새로 수집할 때 (선택)

평소에는 필요 없습니다. 최신 기관 목록을 다시 받고 싶을 때만 합니다.

1. [공공데이터포털](https://www.data.go.kr/data/15059029/openapi.do)에서 활용신청 후 **일반 인증키(Decoding)** 를 확인합니다.
2. 저장소에 있는 `.env.example`을 복사해 `.env`를 만들고, `SERVICE_KEY=` 뒤에 키를 붙여 넣습니다.
   ```
   cp .env.example .env            # Mac·Codespaces
   copy .env.example .env          # Windows
   ```
   ```
   SERVICE_KEY=디코딩키
   ```
   `.env`는 GitHub에 올라가지 않도록 `.gitignore`에 등록되어 있습니다. `.env.example`에는 키를 적지 마세요.
3. `python collect_api.py`를 실행합니다.
   - 원본은 `data/raw/api/API_날짜.csv`로 저장됩니다. 같은 날짜 파일이 있으면 덮어쓰지 않고 `_2`, `_3`을 붙입니다.
   - 기관명 앞의 `+`는 엑셀이 수식으로 읽는 문제를 막기 위해 정리 단계에서 지웁니다.
   - 받은 건수가 0건이거나 전체 건수(totalCount)보다 적으면 실패로 보고 저장하지 않습니다.
   - 오류 메시지에 인증키가 나오지 않도록 `***`로 가립니다.
   - 인증키가 없거나 호출에 실패하면 수집을 건너뛰고 아래 순서로 대체합니다.

| 순서 | 대체 자료 | 언제 |
|---|---|---|
| 1 | `--fallback`으로 지정한 CSV | 실행할 때 직접 지정한 경우 |
| 2 | 기존 `data/processed/API_clean.csv` 그대로 유지 | 지정하지 않았고 정리본이 있는 경우 (기본) |
| 3 | `data/raw/api/`의 가장 최근 원본 | 정리본이 없는 경우 |
| 4 | `data/sample/api_sample.csv` | 원본도 없는 경우 |

```bash
python collect_api.py --fallback data/raw/api/API_20261130.csv   # 실패하면 이 파일로 정리본을 다시 만듦
```

---

## 7. 분석: 자치구별 기관 수 차이 확인

2025년 KOSIS와 2026년 API의 기관 수 차이가 큰 구(영등포구 −22곳, 동작구 −12곳)를 기관 단위로 확인합니다.

```bash
python analysis/gap_check.py                # 기본: 영등포구, 동작구
python analysis/gap_check.py 강서구 성북구   # 다른 구 지정
```

- 공단 파일(2026-06)과 API(2026-11)의 기관 목록을 비교해, 그 사이 **목록에서 빠진 기관**과 **새로 생긴 기관**을 찾습니다.
- 결과: `data/processed/gap_summary.csv`(25개 구 세 시점 기관 수), `data/processed/gap_detail.csv`(지정한 구의 기관 목록)
- 확인 결과와 발표용 정리: **[docs/2_case/gap_case.md](docs/2_case/gap_case.md)**
- 목록에서 빠진 **이유**(폐업, 지정 취소 등)는 이 자료로 알 수 없어서, 사례로 쓸 기관은 직접 확인해야 합니다.

---

## 8. 자주 나는 오류

| 증상 | 원인 | 해결 |
|---|---|---|
| `python`을 인식할 수 없음 | 설치 때 PATH 체크를 안 함 | Python 재설치 시 "Add python.exe to PATH" 체크 |
| `스크립트를 실행할 수 없습니다` (Windows) | PowerShell 보안 설정 | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` 실행 후 다시 activate |
| `No module named ...` | 가상환경이 꺼져 있거나 설치 전 | 줄 앞에 `(.venv)`가 있는지 확인 후 `pip install -r requirements.txt` |
| `FastAPI 서버에 연결할 수 없습니다` | 서버가 꺼져 있음 | 다른 터미널에서 `uvicorn app.main:app --reload` |
| Git 출력에서 한글 파일명이 `\354…`로 보임 | Git 표시 설정 | `git config --global core.quotepath false` |
| 엑셀로 CSV를 열면 기관명이 `#NAME?` | 엑셀이 `+`로 시작하는 글자를 수식으로 읽음 | 자료 처리는 pandas로 하고 엑셀은 확인용으로만 사용 |

---

## 9. 데이터 출처
- KOSIS 시군구별 등급별·자격별 판정 현황(65세 이상): https://kosis.kr/statHtml/statHtml.do?orgId=350&tblId=DT_35006_N009
- KOSIS 시군구별 급여종류별 장기요양기관 현황: https://kosis.kr/statHtml/statHtml.do?orgId=350&tblId=DT_35006_N021
- 국민건강보험공단 장기요양기관 검색 서비스(Open API): https://www.data.go.kr/data/15059029/openapi.do
- 국민건강보험공단 장기요양기관 시설별 현황(기관유형코드 정의): https://www.data.go.kr/data/15124763/fileData.do
