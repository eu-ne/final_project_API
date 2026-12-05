# 최종 제출 점검표 (12/08 23:59 마감)

교수님 최종 제출 안내문의 "저장소에 꼭 들어 있어야 할 내용"을 하나씩 확인한 표입니다.
제출 전에 아래 표의 **상태**가 모두 완료인지 확인합니다.

## 1. 저장소 필수 자료

| 안내문 항목 | 저장소 위치 | 상태 |
|---|---|---|
| 코드: 데이터 수집 | `collect_api.py` | 완료 |
| 코드: 정리·결합 | `build_data.py`, `app/pipeline.py`, `analysis/gap_check.py` | 완료 |
| 코드: API 서버(FastAPI) | `app/main.py`, `app/indicators.py` | 완료 |
| 코드: 화면(Streamlit) | `streamlit_app.py`, `api_client.py` | 완료 |
| README: 설치·실행 방법 | `README.md` 2장 | 완료 |
| README: 인증키 있을 때·없을 때 | `README.md` 2-4, 6장 | 완료 |
| requirements.txt | `requirements.txt` | 완료 |
| 인증키 없이 실행할 샘플 | `data/sample/` (25개 구 전체, 이유는 요건정의서 3장) | 완료 |
| .env.example | `.env.example` (`SERVICE_KEY=` 자리만 있음) | 완료 |
| .env 미업로드, .gitignore 등록 | `.gitignore`의 `.env`, `.env.*`, `*.env` | 완료 (커밋 기록 전체에서 키 업로드 없음 확인, 12/05) |
| 요구사항 1쪽 | `docs/1_submission/requirements_final.md` | 완료 |
| 건수 검증표 | `docs/1_submission/validation_table_final.xlsx` (11/27 원본: `data/reference/`) | 완료 |
| 프롬프트 기록 | `prompts.md` | **팀원별 작성 필요** |
| 팀원별 commit 이력 | GitHub 커밋 기록 | **팀장 커밋 필요** |
| 피드백 1번: 처리는 코드로 | `collect_api.py`의 `clean()` (기관명 `+` 제거) | 완료 |
| 피드백 2번: 차이 큰 구 사례 | `docs/2_case/gap_case.md` (영등포구, 헬스드림복지센터 확인) | 완료 |
| PPT 재료 | `docs/3_presentation/ppt_part.md` (1번 파트 완료, 2·3번 파트 추가 예정) | 완료 |

## 2. 실행 검증

### 2-1. 이미 확인한 것 (12/05, 새로 받은 저장소 기준)

| 확인 내용 | 명령 | 결과 |
|---|---|---|
| 통계 결합·검증표 대조 | `python build_data.py` | 17개 항목 모두 `[통과]` |
| 자동 테스트 | `python -m pytest` | 46개 통과, 2개 건너뜀(FastAPI가 설치되지 않은 환경이라 서버 테스트 제외) |
| 인증키 없이 수집 코드 실행 | `python collect_api.py` | 수집을 건너뛰고 기존 정리본(6,090행) 유지, 파일 변경 없음 |
| 잘못된 키·접속 실패 | `SERVICE_KEY=abc python collect_api.py` | 3회 재시도 후 기존 정리본 유지, 화면에 키가 나오지 않음 |
| 새 PC(Windows 노트북) 실행 | 아래 2-2 순서 6~11번 | 모두 통과, 캡처는 `docs/3_presentation/images/` |
| 새 PC 자동 테스트 | `python -m pytest` | 48개 통과 (건너뜀 0개) |
| 인증키가 있는 환경에서 재수집 | `python collect_api.py` (Codespaces) | 61페이지 정상 수집, 12/5 기준 6,078행. 분석은 11/30 자료로 고정 |

### 2-2. 제출 전에 직접 확인할 것

FastAPI·Streamlit 화면은 설치된 환경(Codespaces 또는 노트북)에서 확인해야 합니다.
**새 폴더에 저장소를 처음부터 받아서** README 순서대로 실행합니다. 평가자도 이 방식으로 확인합니다.

| 순서 | 명령 | 정상이면 | 확인 |
|---|---|---|---|
| 1 | `git clone https://github.com/eu-ne/final_project_API.git check_final` → `cd check_final` | 폴더가 생김 | |
| 2 | 가상환경 만들기·켜기 → `pip install -r requirements.txt` | 오류 없이 설치 | |
| 3 | `python build_data.py` | 모든 줄 `[통과]` | |
| 4 | `python -m pytest` | `failed` 0개, 건너뜀 0개 | |
| 5 | `python collect_api.py` (키 없이) | "기존 정리본을 그대로 사용합니다" | |
| 6 | `uvicorn app.main:app --reload` | `Application startup complete` | |
| 7 | 브라우저 `http://127.0.0.1:8000/docs` | 주소 목록 7개 | |
| 8 | `/indicator`에 자치구 `영등포구`, 서비스 `방문요양` | 천명당 19.75, 서울 16.35 | |
| 9 | `/indicator`에 자치구 `없는구` | 400 응답과 안내 문구, 서버 계속 동작 | |
| 10 | 새 터미널에서 `streamlit run streamlit_app.py` | 화면이 열리고 "FastAPI 서버 연결됨" | |
| 11 | 서버를 끄고 화면 새로고침 | "저장된 CSV로 직접 계산" 안내, 결과 그대로 | |
| 12 | `git status` | 실행 후에도 바뀐 파일 없음 | |

- 12번에서 바뀐 파일이 나오면, 실행할 때마다 파일이 다시 써지는 것이므로 확인이 필요합니다.
- 12/11 발표 시연은 팀 노트북에서 직접 실행합니다. 시연할 노트북에서도 이 표를 한 번 해 둡니다.

---

## 3. 12/11 발표 시연 순서 (5분 이내)

시연할 노트북에서 수업 전에 한 번 미리 해 봅니다. 터미널 2개를 미리 열어 두면 빠릅니다.

| 순서 | 할 일 | 보여줄 것 |
|---|---|---|
| 1 | 터미널 1: `uvicorn app.main:app --reload` | `Application startup complete` |
| 2 | 브라우저 `http://127.0.0.1:8000/docs` | 주소 7개 |
| 3 | `/indicator`에 `영등포구`, `방문요양` | 19.75, 서울 16.35, 2위 |
| 4 | `/indicator`에 `해운대구`, `방문요양` | 400과 안내 문구, 서버는 계속 동작 |
| 5 | 터미널 2: `streamlit run streamlit_app.py` | "FastAPI 서버 연결됨", 영등포구 지표 |
| 6 | 비교할 자치구에 `동작구` 추가 | 막대그래프 색 구분, 비교표 |
| 7 | 터미널 1에서 `Ctrl + C` → 화면 새로고침 | "저장된 CSV로 직접 계산" 안내, 같은 결과 |

- 인터넷이 안 되는 강의실이어도 위 순서는 모두 동작합니다. 인증키와 API 재수집은 시연하지 않습니다.
- 노트북 화면 배율을 키워 두면 뒷자리에서도 잘 보입니다.

---

## 4. 제출 후 변경 기록

안내문 4번: 제출 마감(12/08 23:59) 뒤에 저장소나 PPT를 바꾸면 발표 때 알려야 합니다. 바꿀 때마다 한 줄씩 적습니다.

| 날짜 | 바꾼 파일 | 바꾼 내용 | 이유 |
|---|---|---|---|
| | | | |
