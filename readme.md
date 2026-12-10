# コミケ自動宝の地図作成DiscordBot
## セットアップ
使用には専用サーバーが必要です。
- setting.jsonを変える
    ```
    "url": {
        "webapp": {
            "domainOrigin":""
        },
        "mapImage":{
            "sampleURL":""（マップの画像のURL）
        },
        "cookie": {
            ".ASPXAUTH": ""（空のままにする。値は環境変数 ASPXAUTH に設定）
        },
        "block": {
            "1": "e456",
            "2": "e7",
            "3": "w12",
            "4": "s12"
        },
        "date": {
            "1": "土",
            "2": "日",
            "3": "月"
        },
      }
    ```
- .envを.env.sampleを参考に作成
  ```
    token=str(discord)
    logServer=str(discord)
    logChannel=str(discord)
    ASPXAUTH=str(Web カタログのログイン cookie .ASPXAUTH の値)
    WEBAPP_ORIGIN=str(任意。ComicMarket の URL。settings.json の domainOrigin より優先)
    ```
- docker起動
  - ``docker compose up -d``

## 開催日（3日開催）
- `settings.json` の `date` のキーが開催日になる（`"1"`〜`"3"`、値は曜日）。
- `/generate day:<日>`・`/send day:<日>` の `day` は `date` のキーだけを受け付ける。それ以外は使える値を返して終了する。
- 起動時の地図画像の自動ダウンロード（`setup.py`）も `date` の全日を対象にする。
- 日によって使うホールが違う場合は、任意項目 `blockByDate` で日付ごとに指定できる（無い日は `block` を使う）。
    ```
    "blockByDate": {
        "3": { "1": "w12", "2": "s12" }
    }
    ```

## ログイン cookie
Web カタログのログイン cookie（`.ASPXAUTH`）は環境変数 `ASPXAUTH` から読む。`settings.json` には書かない（コミットしない）。

## テスト
```
pip install -r requirements-dev.txt
python -m pytest
```
`requests` をモックし、`demoData` のデータで 1〜3 日目の地図 PDF と購入リスト PDF が全ホールで生成されることを確認する（Discord や外部サイトには接続しない）。

