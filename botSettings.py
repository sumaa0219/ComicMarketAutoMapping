"""
設定まわりの共通処理

- 接続先（環境変数 WEBAPP_ORIGIN を settings.json より優先）
- ログイン cookie（環境変数 ASPXAUTH から読む）
- /generate・/send の day 引数の検証
- 日付ごとのホール一覧

main.py は import 時に Discord へ接続するので、テストできる処理はここに置く。
"""
import json
import logging
import os

from dotenv import load_dotenv

# mapGen などは main.py の load_dotenv() より先に import されるので、ここでも読む（既存の環境変数は上書きしない）
load_dotenv()

SETTINGS_PATH = "settings.json"


def load_settings(path=SETTINGS_PATH):
    with open(path, "r", encoding="utf-8") as json_file:
        return json.load(json_file)


def webapp_origin(settings):
    """ComicMarket（Web アプリ）の接続先。環境変数 WEBAPP_ORIGIN があれば優先する"""
    origin = os.environ.get("WEBAPP_ORIGIN", "").strip()
    if not origin:
        origin = settings["url"]["webapp"]["domainOrigin"]
    return origin.rstrip("/")


def webapp_url(settings, key):
    """settings["url"]["webapp"][key]（例 "circleList"）の完全な URL"""
    path = settings["url"]["webapp"][key]
    return f"{webapp_origin(settings)}/{path.lstrip('/')}"


_warned_missing_cookie = False


def get_cookies(settings):
    """
    Web カタログ用のログイン cookie。
    環境変数 ASPXAUTH を優先し、無ければ settings.json の値（通常は空）を使う。
    値はログに出さない。
    """
    global _warned_missing_cookie
    value = os.environ.get("ASPXAUTH", "").strip()
    if not value:
        value = settings.get("url", {}).get("cookie", {}).get(".ASPXAUTH", "")
    if not value and not _warned_missing_cookie:
        logging.warning("環境変数 ASPXAUTH が未設定です。Web カタログの取得に失敗する場合は設定してください。")
        _warned_missing_cookie = True
    return {".ASPXAUTH": value}


def available_days(settings):
    """開催日（settings["date"] のキー）"""
    return list(settings["date"].keys())


def validate_day(day, settings):
    """
    day 引数を検証する。
    Returns:
        str | None: 不正ならユーザーに返すメッセージ、正しければ None
    """
    days = available_days(settings)
    if str(day) in days:
        return None
    choices = "、".join(days)
    return f"day には {choices} のいずれかを指定してください（指定された値: {day}）"


def halls_for_day(settings, day):
    """
    その日に生成するホールの一覧。
    settings["blockByDate"][day] があればそれを、無ければ settings["block"] を使う（blockByDate は任意項目）。
    """
    block = settings.get("blockByDate", {}).get(str(day)) or settings["block"]
    return list(block.values())
