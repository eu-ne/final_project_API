"""
api_client.py 테스트 (서버를 띄우지 않고 확인)

실행:  python -m pytest tests/test_api_client.py -v
"""

import pytest
import requests

import api_client as ac


class FakeResponse:
    def __init__(self, status, body=None, bad_json=False):
        self.status_code = status
        self._body = body
        self._bad = bad_json

    def json(self):
        if self._bad:
            raise ValueError("not json")
        return self._body


class FakeSession:
    """requests 대신 넣어 응답·오류를 흉내 냄"""

    def __init__(self, response=None, error=None):
        self.response, self.error, self.calls = response, error, []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        if self.error:
            raise self.error
        return self.response


def test_success_and_params():
    s = FakeSession(FakeResponse(200, {"결과": {"자치구": "영등포구", "천명당_기관수": 19.75}}))
    res = ac.get_indicator("영등포구", "방문요양", session=s, base_url="http://x")
    assert res.ok and res.data["결과"]["천명당_기관수"] == 19.75
    assert s.calls[0] == ("http://x/indicator", {"district": "영등포구", "service": "방문요양"})


def test_compare_list_joined():
    s = FakeSession(FakeResponse(200, {"결과": []}))
    ac.get_compare(["종로구", "중구"], "방문간호", session=s, base_url="")
    assert s.calls[0][1]["districts"] == "종로구,중구"


def test_zero_result_message_kept():
    s = FakeSession(FakeResponse(200, {"건수": 0, "결과": [], "message": "해당 조건의 조회 결과가 없습니다"}))
    res = ac.get_institutions("종로구", "방문간호", session=s, base_url="")
    assert res.ok and res.message == "해당 조건의 조회 결과가 없습니다"
    assert ac.to_dataframe(res).empty


def test_400_message_passed():
    s = FakeSession(FakeResponse(400, {"error": "입력 오류", "message": "'없는구'은(는) 서울시 자치구가 아닙니다."}))
    res = ac.get_indicator("없는구", "방문요양", session=s, base_url="")
    assert not res.ok and "자치구" in res.message


@pytest.mark.parametrize("error, expected", [
    (requests.exceptions.ConnectionError(), ac.SERVER_DOWN_MSG),
    (requests.exceptions.Timeout(), ac.TIMEOUT_MSG),
])
def test_network_errors(error, expected):
    res = ac.get_ranking("방문요양", session=FakeSession(error=error), base_url="")
    assert not res.ok and res.message == expected


def test_server_error_and_bad_json():
    assert not ac.check_health(session=FakeSession(FakeResponse(500, {"message": "서버 오류"})), base_url="").ok
    res = ac.check_health(session=FakeSession(FakeResponse(502, bad_json=True)), base_url="")
    assert not res.ok and "502" in res.message


def test_to_dataframe_list_and_dict():
    lst = ac.ApiResult(True, {"결과": [{"자치구": "A"}, {"자치구": "B"}]})
    one = ac.ApiResult(True, {"결과": {"자치구": "A"}})
    assert len(ac.to_dataframe(lst)) == 2 and len(ac.to_dataframe(one)) == 1
    assert ac.to_dataframe(ac.ApiResult(False)).empty


def test_with_real_fastapi_app():
    """FastAPI 가 설치된 환경(Codespaces)에서는 실제 서버 코드와 연결해 확인"""
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient
    from app.main import app

    c = TestClient(app)
    kw = {"session": c, "base_url": ""}
    assert ac.get_districts(**kw).data["자치구"][0] == "종로구"
    assert ac.get_indicator("강동구", "방문요양", **kw).data["결과"]["천명당_기관수"] == 17.08
    assert len(ac.to_dataframe(ac.get_ranking("방문간호", **kw))) == 25
    bad = ac.get_indicator("없는구", "방문요양", **kw)
    assert not bad.ok and "자치구" in bad.message
