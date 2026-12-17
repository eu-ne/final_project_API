
import json
from pathlib import Path
from shapely.geometry import shape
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
def create_supply_map(df, selected_gu=None): #기존 fast api에서 가져운 순위 데이터프레임을 전달받는 매개변수임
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
        #선택 자치구 경계선 강조
    fig.update_traces(
        marker_line_color="#243447",
        marker_line_width=[
            3.5 if name==selected_gu else 0.8 #선택한 자치구는 3.5px 아닌곳은 0.8 
            for name in df["자치구"]
        ],
        selector=dict(type="choropleth")
    )
    #자치구 이름 및 내부 좌표 저장
    names=[]
    lons=[]
    lats=[]

    for feature in geojson["features"]:
        name=feature["properties"]["name"]
        polygon=shape(feature["geometry"])
        point=polygon.representative_point() #자치구 내부대표 좌표 계산

        names.append(name)
        lons.append(point.x) #리스트 값추가
        lats.append(point.y)

    #지도 위 자치구 이름 표시
    fig.add_scattergeo(#기존 지도에 새로운 시각화 요소 추가
        lon=lons,
        lat=lats,
        text=names,
        mode="text",  #점대신 글자 표시
        textfont=dict(
            size=11,
            color="black"
        ),
        hoverinfo="skip", #글자 자체의 추가 툴팁생략
        showlegend=False #별도 범례 표시하지않음
    )

    fig.update_geos(
        fitbounds="locations",
        visible=False
    )

    fig.update_layout(
        height=450,
        margin=dict(l=0, r=0, t=20, b=0),
        coloraxis_colorbar=dict(
            orientation="h",
            x=0.5,
            xanchor="center",
            y=-0.05,
            yanchor="top",
            thickness=12,
            len=0.8,
            title=dict(
                text="인정자 1000명당 기관수",
                side="top"
            )
        )
    )

    return fig
