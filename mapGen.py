import json
import re
import logging
import requests
from mapping import mapping
from PIL import Image, ImageDraw
import os
from collections import Counter

# ログの設定
logging.basicConfig(filename='generate.log', level=logging.INFO,
                    format='%(asctime)s - %(levelname)s - %(message)s', encoding='utf-8')

with open('settings.json', 'r', encoding="utf-8") as json_file:
    settings = json.load(json_file)


def mapGen(hall, circleJson, dayOption, outFileName):

    targetDay = str(dayOption)
    if targetDay not in settings["date"]:
        logging.warning(f"dayOption={dayOption} は settings.json の date にありません。")

    imagePath = os.path.join(
        settings["map"]["baseMapAssetsDir"], "out", f"{hall}-day{dayOption}.png")
    image = Image.open(imagePath)

    # 日付ごとのサークル数
    dayCounts = Counter(str(circleJson[circleID]["day"]) for circleID in circleJson)
    days = list(settings["date"].keys()) + sorted(d for d in dayCounts if d not in settings["date"])
    logging.info(" ".join(f"{d}日目={dayCounts.get(d, 0)}サークル" for d in days))
    logging.info("登録サークルの情報を取得を完了しました。")

    logging.info(f"{dayOption}日目のマッピングを開始します。")
    mappedCounter = 0
    for i, circleID in enumerate(circleJson):

        # サークル情報の取得
        circleInfo = circleJson[circleID]
        # 指定した日のサークルだけを描く
        if str(circleInfo["day"]) != targetDay:
            continue

        # サークル名前
        circlePlace = circleInfo["place"]
        match = re.match(r"([^\d]*\d+)(\w+)", circlePlace)
        if match:
            base, suffixes = match.groups()
            circlePlaces = [base + suffix for suffix in suffixes]
        else:
            circlePlaces = [circlePlace]  # 注意　リスト型

        priority = circleInfo["priority"]
        print(circlePlaces)
        for circlePlace in circlePlaces:
            image = mapping(image, hall, dayOption, circlePlace,
                            priority)
            logging.debug(f"サークルマッピング:{circlePlace} {priority}")
            mappedCounter += 1
    logging.info(f"{dayOption}日目 {hall}: {dayCounts.get(targetDay, 0)}サークル {mappedCounter}スペースを処理しました。")

    # # 保存
    image.save(outFileName)
    logging.info(f"マップデータ<{ outFileName}>の作成及び保存を完了しました。")


def genCircleInfoList(circleInfos, itemInfos):
    infoList = {}
    itemIDperCircle = {}

    logging.info("購入物とサークルの関係を調べます。")
    for circleInfo in circleInfos:
        if circleInfos[circleInfo]["deleted"] == False:
            itemcircleList = {}
            i = 0
            for item in itemInfos.keys():
                if circleInfos[circleInfo]["id"] == itemInfos[item]["circleId"]:
                    itemcircleList.update({str(i): itemInfos[item]["id"]})
                    i += 1
            itemIDperCircle.update({circleInfo: itemcircleList})
        elif circleInfos[circleInfo]["deleted"] == True:
            logging.warning(f"サークル{circleInfos[circleInfo]['name']}は削除されています。")
    logging.info("すべての購入物とサークルの関係を取得しました。")
    # print(itemIDperCircle)  # サークルごとのアイテムIDのリスト 必要なら出す

    logging.info("すべてのサークル情報に購入物における最高優先度の情報を追加します。")
    for circleInfo in circleInfos:
        if circleInfos[circleInfo]["deleted"] == False:
            info = circleInfos[circleInfo]
            priority = 0
            if circleInfo in itemIDperCircle:  # この行を追加
                for itemIdNum in itemIDperCircle[circleInfo]:  # この行を修正
                    itemID = itemIDperCircle[circleInfo][itemIdNum]  # この行を修正
                    for users in itemInfos[itemID]["users"]:
                        if priority < users["priority"]:
                            priority = users["priority"]
            if priority != 0:
                info["priority"] = priority
                infoList.update({circleInfo: info})
            elif priority == 0:
                logging.warning(
                    f"サークル{circleInfos[circleInfo]['name']}の購入物の優先度は0に設定されています。")
    logging.info("すべてのサークル情報に優先度の情報を追加しました。")

    return infoList, itemIDperCircle

# サークル情報のjsonファイルの形式
# "demo.json"を参照
