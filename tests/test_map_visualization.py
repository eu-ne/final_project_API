import pandas as pd
import pytest

from app.pipeline import SEOUL_GU
from app.map_visualization import (
    load_geojson,
    validate_map_data,
    create_supply_map
)

#테스트용 데이터 생성
def make_test_data():
    return pd.DataFrame({
        "자치구": SEOUL_GU,
        "순위": list(SEOUL_GU)
    })

#1. 정상 데이터 검증
def test_validate_map_data():
    df = make_test_data()
    geojson = load_geojson()

    validate_map_data(df, geojson)

#2. 중복 자치구 검증
def test_duplicate_districts():
    df = make_test_data()
    geojson = load_geojson()

    # 통계 데이터에 중복 자치구 추가
    df.loc[1, "자치구"] = df.loc[0, "자치구"] #첫번째 행 자치구이름을, 두번째 행에 복사=>의도적으로 중복데이터만드는 코드

    with pytest.raises(ValueError, match="통계 데이터에 중복 자치구가 있습니다."):
        validate_map_data(df, geojson)

#3. 자치구 누락 검증
def test_missing_districts():
    df = make_test_data()
    geojson = load_geojson()

    df = df.iloc[:-1] #마지막행 제외 (일부러 24개만들기)


    with pytest.raises(ValueError, match="서울시 자치구 수가 25개와 일치하지 않습니다."):
        validate_map_data(df, geojson)

#4. 자치구 이름 불일치 검증
def test_mismatched_district():
    df = make_test_data()
    geojson = load_geojson()

    # 통계 데이터의 자치구 이름 변경
    df.loc[0, "자치구"] = "이름이 잘못된_자치구"

    with pytest.raises(ValueError, match="통계 데이터와 지도 데이터의 자치구가 일치하지 않습니다."):
        validate_map_data(df, geojson)


def make_supply_data():
    return pd.DataFrame({
        "자치구": list(SEOUL_GU),
        "인정자": [1000] *25,
        "기관수": list(range(1, 26)),
        "천명당_기관수":list(range(1, 26)),
        "순위": list(range(1, 26))  
    })

def test_create_supply_map():
    df = make_supply_data()
    fig = create_supply_map(df)
    assert len(fig.data[0].locations) == 25
    assert list(fig.data[0].locations) == df["자치구"].tolist()
    assert list(fig.data[0].z) == df["천명당_기관수"].tolist()

def test_missing_supply_color():
    df = make_supply_data()

    # 첫 번째 자치구 공급지표를 결측값으로 변경
    df.loc[0, "천명당_기관수"] = float("nan")
    fig = create_supply_map(df)

    # 정상 지역은 24개
    assert len(fig.data[0].locations) == 24

    # 결측 지역은 1개
    assert len(fig.data[1].locations) == 1

    # 결측 지역 이름 확인
    assert fig.data[1].locations[0] == df.loc[0, "자치구"]

    # 회색 설정 확인
    assert fig.data[1].colorscale[0][1] == "#BDBDBD"
    assert fig.data[1].colorscale[-1][1] == "#BDBDBD"

def test_zero_supply_is_valid():
    df = make_supply_data()
    df.loc[0, "기관수"] = 0
    df.loc[0, "천명당_기관수"] = 0

    fig = create_supply_map(df)
    assert len(fig.data[0].locations) == 25
    assert fig.data[0].z[0] == 0

def test_selected_district_border():
    df = make_supply_data()

    selected_gu = df.loc[0, "자치구"]
    fig = create_supply_map(
        df,
        selected_gu=selected_gu
    )

    widths = fig.data[0].marker.line.width

    assert widths[0] == 3.5
    assert all(w == 0.8 for w in widths[1:])