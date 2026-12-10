"""setup.py の自動ダウンロードが settings["date"] の全日（3日分）を対象にすることの確認"""
import json
import os
from unittest import mock

from conftest import REPO_ROOT, FakeResponse, png_bytes


def test_download_all_areas_covers_three_days(tmp_path):
    with open(os.path.join(REPO_ROOT, "settings.json"), encoding="utf-8") as f:
        settings = json.load(f)
    settings["url"]["mapImage"]["sampleURL"] = "https://map.example/img/Day1-e456/2-1.png"
    settings["map"]["baseMapAssetsDir"] = str(tmp_path / "mapimage")
    config = tmp_path / "settings.json"
    config.write_text(json.dumps(settings, ensure_ascii=False), encoding="utf-8")

    requested = []

    def fake_get(url, **kwargs):
        requested.append(url)
        # 各エリアに 0-0.png だけある
        return FakeResponse(200, content=png_bytes()) if url.endswith("/0-0.png") else FakeResponse(404)

    from setup import MapImageDownloader
    with mock.patch("requests.get", side_effect=fake_get):
        total = MapImageDownloader(str(config)).download_all_areas()

    halls = list(settings["block"].values())
    assert total == 3 * len(halls) * 2  # 日 x ホール x (main, sub)
    for day in ["1", "2", "3"]:
        for hall in halls:
            assert f"https://map.example/img/Day{day}-{hall}/0-0.png" in requested
            assert f"https://map.example/img/overlay-Day{day}-{hall}/0-0.png" in requested
            assert (tmp_path / "mapimage" / f"{hall}-day{day}" / "main" / "0-0.png").exists()
