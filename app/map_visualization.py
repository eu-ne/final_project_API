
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


# 지도 데이터 정합성 검증(중복, 개수, 이름 일치 검증)
def validate_map_data(df, geojson):

    # 통계 데이터의 자치구 이름
    data_names = df["자치구"].tolist()
    # GeoJSON의 자치구 이름
    geo_names = [
        feature["properties"]["name"]
        for feature in geojson["features"]
    ]

    # 중복 검증
    if len(data_names) != len(set(data_names)):
        raise ValueError("통계 데이터에 중복 자치구가 있습니다.")

    if len(geo_names) != len(set(geo_names)):
        raise ValueError("GeoJSON에 중복 자치구가 있습니다.")

    # 자치구 개수 검증
    if len(data_names) != 25 or len(geo_names) != 25:
        raise ValueError("서울시 자치구 수가 25개와 일치하지 않습니다.")

    # 자치구 이름 일치 검증(구성요소가 같은지 비교, list는 데이터순서까지만 비교)
    if set(data_names) != set(geo_names):
        raise ValueError("통계 데이터와 지도 데이터의 자치구가 일치하지 않습니다.")


# 공급지표 지도 생성
def create_supply_map(df, selected_gu=None): #기존 fast api에서 가져운 순위 데이터프레임을 전달받는 매개변수임
#계산한 결과를 받아서 시각화만 담당함
    geojson = load_geojson()
    # 지도 생성 전에 데이터 검증
    validate_map_data(df, geojson)

    # 정상데이터와 결측 데이터 분리
    valid_df=df.dropna(subset=["천명당_기관수"]) #결측값 제거
    missing_df=df[df["천명당_기관수"].isna()] #결측

    fig = px.choropleth(
        valid_df,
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
            for name in valid_df["자치구"]
        ],
        selector=dict(type="choropleth")
    )

    # 공급지표 결측 지역은 회색으로 표시
    if not missing_df.empty:
        fig.add_choropleth(
            geojson=geojson,
            locations=missing_df["자치구"],
            featureidkey="properties.name",
            z=[0]*len(missing_df), #결측값은 색상값 0으로 설정
            colorscale=[
                [0, "#BDBDBD"],
                [1, "#BDBDBD"]
            ],
            showscale=False,
            marker_line_color="#243447",
            marker_line_width=[
                3.5 if name==selected_gu else 0.8
                for name in missing_df["자치구"]
            ],
            hovertemplate="%{location}<br>공급지표: 계산 불가<extra></extra>"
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
