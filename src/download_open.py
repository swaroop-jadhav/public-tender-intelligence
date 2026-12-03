"""Download the German IT and software tenders that are open today.

A tender is open if the deadline for offers (or, in two-stage procedures, for
requests to participate) is today or later. Every run saves a dated snapshot,
data/raw/open_YYYY-MM-DD.jsonl, so running it every week builds up a history.

Usage:  python src/download_open.py
"""
import json
import time
from datetime import date

import config
from download_awards import PAGE_SIZE, PAUSE_SECONDS, post


def download_open(today):
    day = f"{today:%Y%m%d}"
    query = (f"buyer-country={config.BUYER_COUNTRY} "
             f"AND classification-cpv IN {config.CPV_FILTER} "
             f"AND notice-type IN (cn-standard cn-social) "
             f"AND (deadline-receipt-tender-date-lot>={day} OR deadline-receipt-request-date-lot>={day})")
    body = {"query": query, "fields": config.OPEN_FIELDS, "limit": PAGE_SIZE, "paginationMode": "ITERATION"}
    notices, total = [], None
    while True:
        data = post(body)
        total = data.get("totalNoticeCount", total)
        page = data.get("notices", [])
        for notice in page:
            notice.pop("links", None)
        notices.extend(page)
        token = data.get("iterationNextToken")
        time.sleep(PAUSE_SECONDS)
        if not token or not page:
            break
        body["iterationNextToken"] = token
    return notices, total


def main():
    today = date.today()
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    notices, total = download_open(today)
    path = config.RAW_DIR / f"open_{today:%Y-%m-%d}.jsonl"
    with path.open("w", encoding="utf-8") as f:
        for notice in notices:
            f.write(json.dumps(notice, ensure_ascii=False) + "\n")
    print(f"{len(notices)} open tenders (API says {total}), saved to {path}")


if __name__ == "__main__":
    main()
