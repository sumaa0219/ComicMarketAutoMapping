"""mapGen・listGen・imgGen を 1〜3 日目で実行し、全ホールで地図 PDF と購入リスト PDF ができることを確認する"""
import os
from unittest import mock

import pytest
from PyPDF2 import PdfReader

from conftest import DAYS, DUMMY_COOKIE, WEBAPP_ORIGIN, expand_places


@pytest.fixture(scope="module")
def modules(bot_env):
    # settings.json を相対パスで読むので、bot_env で chdir した後に import する
    import imgGen
    import listGen
    import mapGen
    from botSettings import webapp_url
    return mapGen, listGen, imgGen, webapp_url


def fetch_webapp(webapp_url, settings):
    import requests
    circle = requests.get(webapp_url(settings, "circleList"), allow_redirects=False).json()
    item = requests.get(webapp_url(settings, "itemList"), allow_redirects=False).json()
    user = requests.get(webapp_url(settings, "user"), allow_redirects=False).json()
    return circle, item, user


@pytest.mark.parametrize("day", [1, 2, 3])
def test_generate_maps_and_buylists_for_all_halls(bot_env, modules, day):
    mapGen, listGen, imgGen, webapp_url = modules
    settings = bot_env["settings"]
    web = bot_env["web"]

    circleInfo, itemInfo, userInfo = fetch_webapp(webapp_url, settings)
    # 接続先は WEBAPP_ORIGIN（環境変数）が使われる
    assert all(c["url"].startswith(WEBAPP_ORIGIN) for c in web.calls[-3:])

    info, itemIDperCircle = mapGen.genCircleInfoList(circleInfo, itemInfo)
    day_circles = {cid for cid, c in info.items() if c["day"] == str(day)}
    assert day_circles, f"{day}日目のサークルがテストデータに無い"

    listGen.circleInfoImageGen(info, itemInfo, itemIDperCircle, day, userInfo)

    mapped_places = []
    real_mapping = mapGen.mapping

    def spy_mapping(image, hall, dayOption, circlePlace, priority):
        mapped_places.append((hall, dayOption, circlePlace))
        return real_mapping(image, hall, dayOption, circlePlace, priority)

    with mock.patch.object(mapGen, "mapping", side_effect=spy_mapping):
        for hall in bot_env["halls"]:
            png = os.path.join("out", "maplist", f"map_day{day}_{hall}.png")
            pdf = os.path.join("out", "maplist", f"map_day{day}_{hall}.pdf")
            mapGen.mapGen(hall, info, day, png)
            assert os.path.exists(png)
            imgGen.png_to_pdf(png, pdf)
            os.remove(png)
            listGen.buylistImageGen(info, day, hall)

    # 地図: 指定した日のサークルのスペースだけを描き、その日のサークルはすべて描いている
    assert {d for _, d, _ in mapped_places} == {day}
    day_places = {p for cid in day_circles for p in expand_places(info[cid]["place"])}
    mapped = {p for _, _, p in mapped_places}
    assert mapped == day_places

    for hall in bot_env["halls"]:
        map_pdf = os.path.join("out", "maplist", f"map_day{day}_{hall}.pdf")
        buy_pdf = os.path.join("out", "buylist", f"buylist_day{day}_{hall}.pdf")
        assert os.path.exists(map_pdf), map_pdf
        assert os.path.exists(buy_pdf), buy_pdf
        assert len(PdfReader(map_pdf).pages) == 1
        assert len(PdfReader(buy_pdf).pages) >= 1

    # Web カタログには環境変数 ASPXAUTH の cookie を送っている
    catalog_calls = [c for c in web.calls if "circle.ms" in c["url"] or "/cut/" in c["url"]]
    assert catalog_calls
    assert all(c["cookies"] == {".ASPXAUTH": DUMMY_COOKIE} for c in catalog_calls)


def test_mapgen_logs_counts_per_day(bot_env, modules):
    mapGen, listGen, _, webapp_url = modules
    circleInfo, itemInfo, _ = fetch_webapp(webapp_url, bot_env["settings"])
    info, _ = mapGen.genCircleInfoList(circleInfo, itemInfo)
    hall = bot_env["halls"][0]
    with mock.patch.object(mapGen.logging, "info") as log_info:
        mapGen.mapGen(hall, info, 3, os.path.join("out", "maplist", "count_test.png"))
    messages = [call.args[0] for call in log_info.call_args_list]
    # mapGen に渡すのは削除済み・優先度 0 を除いた info
    counts = {d: sum(1 for c in info.values() if c["day"] == d) for d in DAYS}
    assert f"1日目={counts['1']}サークル 2日目={counts['2']}サークル 3日目={counts['3']}サークル" in messages


def test_cookie_value_is_not_logged(bot_env, modules, caplog, capsys):
    mapGen, listGen, _, webapp_url = modules
    import botSettings
    circleInfo, itemInfo, userInfo = fetch_webapp(webapp_url, bot_env["settings"])
    info, itemIDperCircle = mapGen.genCircleInfoList(circleInfo, itemInfo)
    with caplog.at_level("DEBUG"):
        listGen.circleInfoImageGen(info, itemInfo, itemIDperCircle, 1, userInfo)
        listGen.buylistImageGen(info, 1, bot_env["halls"][0])
        # 未設定時の警告にも値は出ない
        botSettings._warned_missing_cookie = False
        with mock.patch.dict(os.environ, {"ASPXAUTH": ""}):
            botSettings.get_cookies(bot_env["settings"])
    out = capsys.readouterr()
    assert "ASPXAUTH が未設定" in caplog.text
    assert DUMMY_COOKIE not in caplog.text
    assert DUMMY_COOKIE not in out.out + out.err
