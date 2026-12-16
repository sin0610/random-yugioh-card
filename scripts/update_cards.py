
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import json
import time
import os
import tempfile
from pathlib import Path

# ==========================================
# 設定
# ==========================================

BASE_URL = "https://yugioh-wiki.net/"
START_OFFSET = 800
PAGE_SIZE = 200

# 異常に少ない件数で上書きしないための安全基準
MIN_EXPECTED_CARDS = 100

OUTPUT_FILE = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "cards.json"
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; CardListUpdater/1.0)"
}

TIMEOUT = 30
WAIT_SECONDS = 1


# ==========================================
# 1ページ分のデータを取得
# ==========================================

def fetch_page(offset):
    params = {
        "cmd": "list",
        "offset": offset
    }

    response = requests.get(
        BASE_URL,
        params=params,
        headers=HEADERS,
        timeout=TIMEOUT
    )

    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    page_links = []

    for link in soup.find_all("a", href=True):
        href = link["href"]
        title = link.get_text(strip=True)

        if not title:
            continue

        if not href.startswith("/?"):
            continue

        if "cmd=" in href or "skin=" in href:
            continue

        page_links.append({
            "title": title,
            "href": href
        })

    if not page_links:
        raise RuntimeError(
            f"offset={offset} でページ一覧を取得できませんでした。"
        )

    return page_links


# ==========================================
# カードページを全件取得
# ==========================================

def collect_cards():
    offset = START_OFFSET

    cards = {}
    total_pages = 0

    found_card_before = False

    while True:
        print(f"offset={offset} を取得中...")

        page_links = fetch_page(offset)

        total_pages += len(page_links)

        current_cards = []

        for page in page_links:
            title = page["title"]

            if title.startswith("《"):
                current_cards.append({
                    "title": title,
                    "url": urljoin(BASE_URL, page["href"])
                })

        print(f"今回取得: {len(page_links)}")
        print(f"今回のカードページ: {len(current_cards)}")

        # カードページを登録
        if len(current_cards) > 0:

            found_card_before = True

            for card in current_cards:
                cards[card["title"]] = card

            print(f"新規追加: {len(current_cards)}")
            print(f"累計カード数: {len(cards)}")

        # 発見後に0件になったら終了
        elif found_card_before:

            print(
                "カードページが0件になったため、"
                "取得を終了します。"
            )

            break

        else:

            print(
                "まだカードページが見つかっていません。"
                "次のページを取得します。"
            )

        # 最後のページに到達した場合
        if len(page_links) < PAGE_SIZE:
            print("最後のページに到達しました。")
            break

        offset += PAGE_SIZE

        time.sleep(WAIT_SECONDS)

    # ======================================
    # 取得結果の安全確認
    # ======================================

    if not found_card_before:
        raise RuntimeError(
            "カードページが1件も見つかりませんでした。"
            "既存のcards.jsonは変更しません。"
        )

    if len(cards) < MIN_EXPECTED_CARDS:
        raise RuntimeError(
            f"カードページ数が少なすぎます: {len(cards)}件\n"
            f"安全基準: {MIN_EXPECTED_CARDS}件以上\n"
            "既存のcards.jsonは変更しません。"
        )

    return list(cards.values()), total_pages


# ==========================================
# JSONを安全に保存
# ==========================================

def save_json_safely(cards):

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    fd, temp_path = tempfile.mkstemp(
        suffix=".tmp",
        dir=OUTPUT_FILE.parent
    )

    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(
                cards,
                file,
                ensure_ascii=False,
                indent=2
            )

        # JSONとして正常か確認
        with open(temp_path, "r", encoding="utf-8") as file:
            json.load(file)

        # 正常なら置き換える
        os.replace(temp_path, OUTPUT_FILE)

    except Exception:
        if os.path.exists(temp_path):
            os.remove(temp_path)

        raise


# ==========================================
# メイン処理
# ==========================================

def main():

    print("遊戯王カードWikiに接続しています...")
    print()

    try:

        cards, total_pages = collect_cards()

        print()
        print("========== 取得結果 ==========")
        print(f"取得したページ数: {total_pages}")
        print(f"カードページ数: {len(cards)}")

        print()
        print("cards.jsonを保存しています...")

        save_json_safely(cards)

        print()
        print("========== 完了 ==========")
        print(f"保存先: {OUTPUT_FILE}")
        print(f"保存件数: {len(cards)}")

    except Exception as error:

        print()
        print("========== エラー ==========")
        print(error)
        print()
        print("既存のcards.jsonは変更していません。")

        raise


if __name__ == "__main__":
    main()
