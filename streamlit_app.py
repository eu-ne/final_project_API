"""
케어인사이트 Streamlit 화면

실행:  streamlit run streamlit_app.py
       (먼저 다른 터미널에서 uvicorn app.main:app --reload 로 서버를 켜 두면 서버와 연결됩니다)

화면은 api_client.py 의 함수로 FastAPI 서버를 부릅니다.
서버에 연결할 수 없으면(서버가 꺼져 있거나 Streamlit 무료 배포처럼 서버가 없는 환경)
같은 계산 모듈(app/indicators.py)로 CSV를 직접 읽어 결과를 보여 줍니다.
"""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

import api_client as api
from app import indicators as ind
from app.pipeline import SEOUL_GU, SERVICES, load_dataset
from app.map_visualization import create_supply_map

st.set_page_config(page_title="케어인사이트", page_icon="🏠", layout="wide")

COLS = {"순위": "순위", "자치구": "자치구", "인정자": "인정자(2025)", "기관수": "기관 수(2025)",
        "천명당_기관수": "1,000명당 기관 수", "서울대비_차이": "서울 대비",
        "API_2026_기록수": "기관 수(2026 API)", "변화": "2025→2026 차이", "비고": "비고"}


# ------------------------------------------------------------------
# 서버 호출 (서버에 연결할 수 없으면 CSV로 직접 계산)
# ------------------------------------------------------------------
@st.cache_resource
def local_data():
    return load_dataset()


LOCAL = {
    "indicator": lambda d, s: ind.get_indicator(local_data(), d, s),
    "ranking": lambda s: ind.get_ranking(local_data(), s),
    "compare": lambda ds, s: ind.get_compare(local_data(), ",".join(ds), s),
    "institutions": lambda d, s: ind.get_institutions(local_data(), d, s),
}
REMOTE = {"indicator": api.get_indicator, "ranking": api.get_ranking,
          "compare": api.get_compare, "institutions": api.get_institutions}


def fetch(name: str, *args) -> api.ApiResult:
    res = REMOTE[name](*args)
    if res.ok or res.message not in (api.SERVER_DOWN_MSG, api.TIMEOUT_MSG):
        st.session_state.setdefault("mode", "server")
        return res
    # 서버 연결 실패 → CSV로 직접 계산
    st.session_state["mode"] = "local"
    try:
        body = LOCAL[name](*args)
        return api.ApiResult(True, data=body, message=body.get("message"))
    except ind.InputError as e:
        return api.ApiResult(False, message=str(e))
    except Exception as e:  # noqa: BLE001 - 화면이 멈추지 않도록
        return api.ApiResult(False, message=f"자료를 읽는 중 오류가 발생했습니다: {e}")


def show(res: api.ApiResult) -> bool:
    """실패면 안내 문구를 보여 주고 False"""
    if not res.ok:
        st.warning(res.message or "조회에 실패했습니다.")
        return False
    if res.data is None or res.data.get("결과") in (None, []):
        st.info(res.message or ind.NO_RESULT_MSG)
        return False
    return True


def fmt(v, unit="") -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "계산 불가"
    return f"{v:,.2f}{unit}" if isinstance(v, float) else f"{v:,}{unit}"


# ------------------------------------------------------------------
# 사이드바: 조회 조건
# ------------------------------------------------------------------
st.session_state.pop("mode", None)
st.sidebar.header("조회 조건")
gu = st.sidebar.selectbox("자치구", SEOUL_GU)
service = st.sidebar.radio("서비스 유형", list(SERVICES), horizontal=True)
compare = st.sidebar.multiselect("비교할 자치구 (최대 5개)", [g for g in SEOUL_GU if g != gu], max_selections=5)

ind_res = fetch("indicator", gu, service)
rank_res = fetch("ranking", service)
inst_res = fetch("institutions", gu, service)

if st.session_state.get("mode") == "local":
    st.sidebar.warning("FastAPI 서버에 연결할 수 없어 저장된 CSV로 직접 계산해 표시합니다.")
else:
    st.sidebar.success(f"FastAPI 서버 연결됨\n\n{api.BASE_URL}")

# ------------------------------------------------------------------
# 제목과 주요 지표
# ------------------------------------------------------------------
st.title("🏠 케어인사이트")
st.caption("서울시 장기요양서비스 수요·공급 비교 — 신규 돌봄서비스 입지 후보를 고르기 위한 참고자료")

st.subheader(f"{gu} · {service}")
if show(ind_res):
    r, seoul = ind_res.data["결과"], ind_res.data["서울시_전체"]
    change = r["API_2026_기록수"] - r["기관수"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("65세 이상 인정자 (2025)", fmt(r["인정자"], "명"))
    c2.metric("기관 수 (2025 KOSIS)", fmt(r["기관수"], "개"))
    c3.metric("인정자 1,000명당 기관 수", fmt(r["천명당_기관수"], "개"),
              delta=None if r["서울대비_차이"] is None
              else f"{r['서울대비_차이']:+.2f} (서울 {seoul['천명당_기관수']})")
    c4.metric("기관 수 (2026 API)", fmt(r["API_2026_기록수"], "개"), delta=f"{change:+d} (2025 대비)")
    if r["천명당_기관수"] is not None:
        st.caption(f"서울 25개 구 중 공급 부족 순위 {r['순위']}위 (1,000명당 기관 수가 적은 순) · "
                   f"계산: {r['기관수']} ÷ {r['인정자']:,} × 1,000 = {r['천명당_기관수']:.2f}")

tab1, tab2, tab3 = st.tabs(["📊 자치구 비교", "🔄 2025 → 2026 기관 수 (API 결합)", "📋 API 기관 목록"])

# ------------------------------------------------------------------
# 탭1: 25개 구 그래프와 비교표
# ------------------------------------------------------------------
with tab1:
    if show(rank_res):
        table = api.to_dataframe(rank_res)

        #공급부족 지역 지도
        map_col, rank_col=st.columns([3,2])
        
        with map_col:
            st.subheader("서울시 공급 부족 지역 지도")

            try:
                fig=create_supply_map(table, selected_gu=gu) #사이드바 선택값이 지도 생성 함수로 전달
                st.plotly_chart(fig, use_container_width=True)
            except (ValueError, FileNotFoundError) as e: #valueError: 지도 생성 중 오류 발생, FileNotFoundError: 지도 파일 없음
                st.error(f"지도 생성 중 오류가 발생했습니다: {e}")

        with rank_col:
            st.subheader("공급 부족 TOP 5")
            top5=(
                table.dropna(subset=["천명당_기관수"]) #결측값 제외
                .sort_values("천명당_기관수") #오름차순 정렬
                .head(5) 
            )
            #top5 가로 막대그래프
            top_chart=alt.Chart(top5).mark_bar(
                color="#C55A48",
                cornerRadiusEnd=4
            ).encode(
                x=alt.X(
                    "천명당_기관수:Q",
                    title="1000명당 기관 수"
                ),
            y=alt.Y(
                "자치구:N",
                sort="x",
                title=None
            ),
            tooltip=[
                "순위",
                "자치구",
                "인정자",
                "기관수",
                "천명당_기관수"
            ]
            ).properties(height=280)

            st.altair_chart(
                top_chart,
                use_container_width=True
            )

            st.dataframe(
                top5[["순위","자치구","천명당_기관수"]]
                .rename(columns=COLS), #기존에 정의한 화면용 열이름 적용
                hide_index=True,
                use_container_width=True
            )

            st.dataframe(
                top5[["순위","자치구","천명당_기관수"]]
                .rename(columns=COLS), #기존에 정의한 화면용 열이름 적용
                hide_index=True,
                use_container_width=True
            )


        #지도해석 안내
        st.caption(
            "**지도 해석 안내**\n\n"
            "- 붉은색일수록 상대적으로 공급 수준이 낮은 지역\n"
            "- 회색은 데이터 부족 또는 공급지표 계산 불가 지역\n"
            "- 공급 수준만으로 사업성을 판단할 수 없음"
        )

        st.divider()
        st.subheader("25개 자치구별 공급 수준 비교")

        seoul = rank_res.data["서울시_전체"]
        chart_df = table.dropna(subset=["천명당_기관수"]).assign(구분=lambda d: d["자치구"].map(
            lambda g: "선택 자치구" if g == gu else ("비교 자치구" if g in compare else "기타")))
        bars = alt.Chart(chart_df).mark_bar().encode(
            x=alt.X("자치구:N", sort="y", title=None), #공급지표가 낮은 지역부터 표시
            y=alt.Y("천명당_기관수:Q", title="인정자 1,000명당 기관 수"),
            color=alt.Color("구분:N", legend=alt.Legend(orient="top", title=None),
                            scale=alt.Scale(domain=["선택 자치구", "비교 자치구", "기타"],
                                            range=["#e4572e", "#f3a712", "#a9b4c2"])),
            tooltip=["자치구", "인정자", "기관수", "천명당_기관수", "순위"])
        line = alt.Chart(pd.DataFrame({"y": [seoul["천명당_기관수"]]})).mark_rule(
            strokeDash=[6, 4], color="black").encode(y="y:Q")
        st.altair_chart(bars + line, use_container_width=True)
        st.caption(f"점선 = 서울시 전체 {seoul['천명당_기관수']}개 "
                   f"(서울 전체 기관 {seoul['기관수']:,}개 ÷ 인정자 {seoul['인정자']:,}명 × 1,000, 자치구 평균 아님)")

        if compare:
            st.markdown("**선택한 자치구 비교**")
            cmp_res = fetch("compare", [gu, *compare], service)
            if show(cmp_res):
                st.dataframe(api.to_dataframe(cmp_res).drop(columns=["비고"]).rename(columns=COLS),
                             hide_index=True, use_container_width=True)

        st.markdown("**25개 자치구 공급 부족 순위)**")
        st.dataframe(table[["순위", "자치구", "인정자", "기관수", "천명당_기관수", "서울대비_차이", "비고"]]
                     .rename(columns=COLS), hide_index=True, use_container_width=True)

# ------------------------------------------------------------------
# 탭2: KOSIS 2025 + API 2026 결합
# ------------------------------------------------------------------
with tab2:
    if show(rank_res):
        st.info(rank_res.data["주의"])
        table = api.to_dataframe(rank_res)
        table["변화"] = table["API_2026_기록수"] - table["기관수"]
        st.dataframe(table[["자치구", "기관수", "API_2026_기록수", "변화"]]
                     .sort_values("변화").rename(columns=COLS), hide_index=True, use_container_width=True)
        total_api = int(table["API_2026_기록수"].sum())
        total_kosis = rank_res.data["서울시_전체"]["기관수"]
        st.caption(f"서울시 전체: 2025년 KOSIS {total_kosis:,}개 → 2026년 API {total_api:,}건 "
                   f"({total_api - total_kosis:+d}) · API 수집일시 {rank_res.data['API_수집일시']}")

# ------------------------------------------------------------------
# 탭3: API 기관 목록
# ------------------------------------------------------------------
with tab3:
    if show(inst_res):
        st.write(f"{gu} {service} 기관 **{inst_res.data['건수']}곳** "
                 f"(국민건강보험공단 장기요양기관 API, 수집일시 {inst_res.data['API_수집일시']})")
        st.dataframe(api.to_dataframe(inst_res), hide_index=True, use_container_width=True)

st.divider()
st.caption("출처: KOSIS 장기요양 판정 현황(2025), KOSIS 급여종류별 장기요양기관 현황(2025), "
           "국민건강보험공단 장기요양기관 검색 API(2026). "
           "인정자 수는 실제 이용자 수와 다르며, 기관 수만으로 정원·인력·접근성·사업성을 판단할 수 없습니다.")
