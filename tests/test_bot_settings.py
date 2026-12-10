"""botSettings（day 検証・接続先・cookie・日付別ホール）と settings.json の内容のテスト"""
import ast
import json
import os
from unittest import mock

import pytest

from conftest import REPO_ROOT

import botSettings


def repo_settings(name="settings.json"):
    with open(os.path.join(REPO_ROOT, name), encoding="utf-8") as f:
        return json.load(f)


@pytest.mark.parametrize("name", ["settings.json", "settings.json.demo"])
def test_settings_have_three_days_and_no_cookie(name):
    settings = repo_settings(name)
    assert list(settings["date"].keys()) == ["1", "2", "3"]
    # ログイン cookie はリポジトリに置かない（環境変数 ASPXAUTH から読む）
    assert settings["url"]["cookie"][".ASPXAUTH"] == ""


@pytest.mark.parametrize("day", [1, 2, 3, "1", "3"])
def test_validate_day_accepts_configured_days(day):
    assert botSettings.validate_day(day, repo_settings()) is None


@pytest.mark.parametrize("day", [0, 4, -1, 10, "x"])
def test_validate_day_rejects_other_values(day):
    message = botSettings.validate_day(day, repo_settings())
    assert message == f"day には 1、2、3 のいずれかを指定してください（指定された値: {day}）"


def test_validate_day_follows_settings_keys():
    settings = {"date": {"1": "土", "2": "日"}}
    assert botSettings.validate_day(2, settings) is None
    assert "1、2" in botSettings.validate_day(3, settings)


def test_webapp_origin_prefers_env():
    settings = {"url": {"webapp": {"domainOrigin": "https://from-settings.example/", "circleList": "/api/db/circle"}}}
    with mock.patch.dict(os.environ, {"WEBAPP_ORIGIN": ""}):
        assert botSettings.webapp_url(settings, "circleList") == "https://from-settings.example/api/db/circle"
    with mock.patch.dict(os.environ, {"WEBAPP_ORIGIN": "http://localhost:3000/"}):
        assert botSettings.webapp_origin(settings) == "http://localhost:3000"
        assert botSettings.webapp_url(settings, "circleList") == "http://localhost:3000/api/db/circle"


def test_get_cookies_reads_env():
    settings = {"url": {"cookie": {".ASPXAUTH": ""}}}
    with mock.patch.dict(os.environ, {"ASPXAUTH": "from-env"}):
        assert botSettings.get_cookies(settings) == {".ASPXAUTH": "from-env"}
    with mock.patch.dict(os.environ, {"ASPXAUTH": ""}):
        assert botSettings.get_cookies(settings) == {".ASPXAUTH": ""}


def test_halls_for_day_with_optional_block_by_date():
    settings = repo_settings()
    assert botSettings.halls_for_day(settings, 3) == list(settings["block"].values())
    settings["blockByDate"] = {"3": {"1": "w12", "2": "s12"}}
    assert botSettings.halls_for_day(settings, 3) == ["w12", "s12"]
    assert botSettings.halls_for_day(settings, 1) == list(settings["block"].values())


def test_main_commands_validate_day_before_work():
    """main.py は import すると Discord に接続するので、構文木で /generate と /send が最初に validate_day を呼ぶことを確認する"""
    with open(os.path.join(REPO_ROOT, "main.py"), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.AsyncFunctionDef)}
    for name in ["generate", "send"]:
        body = [n for n in funcs[name].body if not isinstance(n, ast.Global)]
        calls = [n for n in ast.walk(body[0]) if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "validate_day"]
        assert calls, f"{name} の最初の処理が validate_day ではない"
        # 不正値なら send_message して return する
        assert isinstance(body[1], ast.If) and isinstance(body[1].body[-1], ast.Return)
