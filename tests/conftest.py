"""
テスト共通の準備

- 一時ディレクトリに settings.json とフォントをコピーして chdir する（各モジュールは import 時に相対パスで読む）
- requests.get をモックし、demoData を元にした Web アプリ / Web カタログの偽レスポンスを返す
- 地図のベース画像（タイル）をダミーで作り、areaImage.genAllAreaMapImage() で合成する
"""
import copy
import io
import json
import os
import re
import shutil
import sys
from unittest import mock

import pytest
from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

DAYS = ["1", "2", "3"]
DUMMY_COOKIE = "dummy-aspxauth-for-test"
WEBAPP_ORIGIN = "http://webapp.test"
CATALOG_ORIGIN = "https://webcatalog-free.circle.ms"
PLACE_PATTERN = re.compile(r"([^\d]*\d+)(\w+)")


def load_demo(name):
    with open(os.path.join(REPO_ROOT, "demoData", name), encoding="utf-8") as f:
        return json.load(f)


def first_place(place):
    """listGen / mapGen と同じ規則で、"あ01ab" → "あ01a" のような最初のスペースにする"""
    match = PLACE_PATTERN.match(place)
    if match:
        base, suffixes = match.groups()
        return base + suffixes[0]
    return place


def expand_places(place):
    """"あ01ab" → ["あ01a", "あ01b"]（mapGen と同じ規則）"""
    match = PLACE_PATTERN.match(place)
    if match:
        base, suffixes = match.groups()
        return [base + suffix for suffix in suffixes]
    return [place]


def build_demo_circles():
    """demoData は 1・2 日目だけなので、3 件に 1 件を 3 日目にして 3 日分にする"""
    circles = copy.deepcopy(load_demo("circle.json"))
    for i, circle_id in enumerate(sorted(circles)):
        if i % 3 == 2:
            circles[circle_id]["day"] = "3"
    return circles


class FakeResponse:
    def __init__(self, status_code=200, json_data=None, content=b""):
        self.status_code = status_code
        self._json = json_data
        self.content = content

    def json(self):
        return self._json

    def iter_content(self, chunk_size=8192):
        yield self.content

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            raise requests.HTTPError(f"HTTP {self.status_code}")


def png_bytes(size=(60, 90), color=(200, 220, 240)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return buf.getvalue()


class FakeWeb:
    """Web アプリ（/api/db/*）と Web カタログ（Map/Circle）の偽物"""

    def __init__(self, circles, items, users, halls):
        self.circles = circles
        self.items = items
        self.users = users
        self.halls = halls
        self.calls = []
        # サークルをホールに割り振る（全ホール・全日にサークルがあるように順番に）
        self.hall_of = {}
        self.wid_of = {}
        for i, circle_id in enumerate(sorted(circles)):
            self.hall_of[circle_id] = halls[i % len(halls)]
            self.wid_of[circle_id] = 100000 + i
        self.circle_by_wid = {wid: circles[cid] for cid, wid in self.wid_of.items()}

    def mapping2(self, day, hall):
        """GetMapping2: その日・そのホールのスペース → {wid, id}"""
        result = {}
        for circle_id, circle in self.circles.items():
            if circle["day"] == day and self.hall_of[circle_id] == hall:
                wid = self.wid_of[circle_id]
                result[first_place(circle["place"])] = {"wid": wid, "id": wid}
        return result

    def map_data(self, hall):
        """GetMapDataFromExcel: そのホールのスペースの配置"""
        mapcsv = []
        dirs = ["左", "右", "上", "下"]
        spaces = sorted({first_place(c["place"])[:3] for cid, c in self.circles.items() if self.hall_of[cid] == hall})
        for i, space in enumerate(spaces):
            mapcsv.append({"space": space, "locate": [1 + i % 17, 1 + (i // 17) % 17], "dirbase": dirs[i % 4]})
        return {"mapcsv": mapcsv}

    def get(self, url, cookies=None, allow_redirects=True, stream=False, **kwargs):
        self.calls.append({"url": url, "cookies": cookies})
        if url.startswith(WEBAPP_ORIGIN):
            path = url[len(WEBAPP_ORIGIN):]
            data = {"/api/db/circle": self.circles, "/api/db/item": self.items, "/api/db/user": self.users}.get(path)
            return FakeResponse(200 if data is not None else 404, data)
        if "/Map/GetMapping2" in url:
            day = re.search(r"day=Day(\d+)", url).group(1)
            hall = re.search(r"hall=([^&]+)", url).group(1)
            return FakeResponse(200, self.mapping2(day, hall))
        if "/Map/GetMapDataFromExcel" in url:
            return FakeResponse(200, self.map_data(url.split("hall=")[-1]))
        match = re.search(r"/Circle/(\d+)/DetailJson", url)
        if match:
            circle = self.circle_by_wid[int(match.group(1))]
            return FakeResponse(200, {
                "CircleCutUrls": [f"/cut/{match.group(1)}.png"],
                "HaichiStr": f"{circle['day']}日目 {circle['place']}",
                "Name": circle["name"],
                "Author": "テスト作者",
            })
        if "/cut/" in url:
            return FakeResponse(200, content=png_bytes())
        return FakeResponse(404)


def make_dummy_tiles(base_dir, hall, day):
    """地図タイル（2x2 枚）をダミーで作る。合成後はおよそ 419x419 px（cellSize 21 で 20 マス）"""
    tile_dir = os.path.join(base_dir, f"{hall}-day{day}", "main")
    os.makedirs(tile_dir, exist_ok=True)
    for x in range(2):
        for y in range(2):
            Image.new("RGBA", (210, 210), (255, 255, 255, 255)).save(os.path.join(tile_dir, f"{x}-{y}.png"))


@pytest.fixture(scope="session")
def bot_env(tmp_path_factory):
    workdir = tmp_path_factory.mktemp("bot")
    shutil.copy(os.path.join(REPO_ROOT, "settings.json"), workdir / "settings.json")
    shutil.copy(os.path.join(REPO_ROOT, "GenEiNuGothic-EB.ttf"), workdir / "GenEiNuGothic-EB.ttf")

    with open(workdir / "settings.json", encoding="utf-8") as f:
        settings = json.load(f)
    halls = list(settings["block"].values())

    circles = build_demo_circles()
    web = FakeWeb(circles, load_demo("item.json"), load_demo("user.json"), halls)

    old_cwd = os.getcwd()
    os.chdir(workdir)
    env = mock.patch.dict(os.environ, {"ASPXAUTH": DUMMY_COOKIE, "WEBAPP_ORIGIN": WEBAPP_ORIGIN})
    get_patch = mock.patch("requests.get", side_effect=web.get)
    env.start()
    get_patch.start()
    try:
        base_dir = settings["map"]["baseMapAssetsDir"]
        for day in DAYS:
            for hall in halls:
                make_dummy_tiles(base_dir, hall, day)

        import areaImage
        areaImage.genAllAreaMapImage()

        yield {"workdir": workdir, "settings": settings, "halls": halls, "web": web, "circles": circles}
    finally:
        get_patch.stop()
        env.stop()
        os.chdir(old_cwd)
