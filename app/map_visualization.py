
import json
from pathlib import Path

import plotly.express as px


# GeoJSON 파일 경로 설정
GEO_PATH = (
    Path(__file__).resolve().parents[1] #프로젝트 최상위폴더
    / "data"
    / "geo"
    / "seoul_districts.geojson"
)


# 지도 데이터 불러오기
def load_geojson():
    with open(GEO_PATH, encoding="utf-8") as file:
        return json.load(file)


# 공급지표 지도 생성
def create_supply_map(df): #기존 fast api에서 가져운 순위 데이터프레임을 전달받는 매개변수임
#계산한 결과를 받아서 시각화만 담당함
    geojson = load_geojson()

    fig = px.choropleth(
        df,
        geojson=geojson,
        locations="자치구",
        featureidkey="properties.name",
        color="천명당_기관수",
        color_continuous_scale="RdYlGn",
        hover_name="자치구",
        hover_data=[
            "순위",
            "인정자",
            "기관수",
            "천명당_기관수"
        ],
        labels={
            "천명당_기관수": "1,000명당 기관 수",
            "순위": "공급 부족 순위"
        }
    )

    fig.update_geos(
        fitbounds="locations",
        visible=False
    )

    fig.update_layout(
        height=550,
        margin=dict(l=0, r=0, t=20, b=0)
    )

    return fig
