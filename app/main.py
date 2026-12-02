"""
케어인사이트 FastAPI 서버

실행:  uvicorn app.main:app --reload
문서:  http://127.0.0.1:8000/docs
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from . import indicators as ind
from .pipeline import SEOUL_GU, SERVICES, load_dataset

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("careinsight")

app = FastAPI(
    title="케어인사이트 API",
    description="서울시 25개 자치구 장기요양 인정자 1,000명당 방문요양·방문간호 기관 수 조회",
    version="1.0.0",
)

DATA = load_dataset()
log.info("데이터 출처: %s", DATA.sources)


# ------------------------------------------------------------------
# 예외 처리: 서버가 멈추지 않고 안내 메시지를 반환
# ------------------------------------------------------------------
@app.exception_handler(ind.InputError)
async def input_error_handler(request: Request, exc: ind.InputError):
    return JSONResponse(status_code=400, content={"error": "입력 오류", "message": str(exc)})


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception):
    log.exception("처리 중 오류")
    return JSONResponse(status_code=500,
                        content={"error": "서버 오류", "message": "요청을 처리하는 중 문제가 발생했습니다."})


# ------------------------------------------------------------------
# 엔드포인트
# ------------------------------------------------------------------
@app.get("/health", summary="서버 상태와 데이터 출처")
def health():
    return {"status": "ok", "데이터_출처": DATA.sources, "API_수집일시": DATA.api_collected_at,
            "자치구_수": len(DATA.kosis), "API_행수": len(DATA.api)}


@app.get("/districts", summary="자치구 목록")
def districts():
    return {"자치구": SEOUL_GU}


@app.get("/services", summary="서비스 유형 목록")
def services():
    return {"서비스": list(SERVICES)}


@app.get("/indicator", summary="선택 자치구의 공급지표와 서울시 전체 비교")
def indicator(district: str | None = None, service: str | None = None):
    return ind.get_indicator(DATA, district, service)


@app.get("/ranking", summary="25개 자치구 공급지표 정렬")
def ranking(service: str | None = None):
    return ind.get_ranking(DATA, service)


@app.get("/compare", summary="여러 자치구 비교 (쉼표 구분)")
def compare(districts: str | None = None, service: str | None = None):
    return ind.get_compare(DATA, districts, service)


@app.get("/institutions", summary="API 수집 기관 목록 (2026)")
def institutions(district: str | None = None, service: str | None = None):
    return ind.get_institutions(DATA, district, service)
