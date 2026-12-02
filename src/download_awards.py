"""Download German IT and software contract award notices from the TED API.

One JSON-lines file per month in data/raw/. Months that already exist are skipped,
so the script can be stopped and started again.
"""
import json
import time
from datetime import date

import requests

import config

PAGE_SIZE = 250        # maximum the API allows
PAUSE_SECONDS = 4      # the API answers 429 (too many requests) if we go faster
MAX_RETRIES = 6


def month_range(start, end):
    """Yield (first_day, first_day_of_next_month) for every month from start to end."""
    year, month = map(int, start.split("-"))
    end_year, end_month = map(int, end.split("-"))
    while (year, month) <= (end_year, end_month):
        first = date(year, month, 1)
        nxt = date(year + (month == 12), month % 12 + 1, 1)
        yield first, nxt
        year, month = nxt.year, nxt.month


def post(body):
    """POST to the search API, waiting and retrying when we are rate limited."""
    for attempt in range(MAX_RETRIES):
        response = requests.post(config.TED_SEARCH_URL, json=body, timeout=120)
        if response.status_code == 200:
            return response.json()
        if response.status_code in (429, 500, 502, 503, 504):
            wait = 30 * (attempt + 1)
            print(f"  status {response.status_code}, waiting {wait} s ...")
            time.sleep(wait)
            continue
        raise RuntimeError(f"API error {response.status_code}: {response.text[:300]}")
    raise RuntimeError("Too many retries")


def download_month(first, nxt):
    query = (f"buyer-country={config.BUYER_COUNTRY} "
             f"AND classification-cpv IN {config.CPV_FILTER} "
             f"AND notice-type=can-standard "
             f"AND publication-date>={first:%Y%m%d} AND publication-date<{nxt:%Y%m%d}")
    body = {"query": query, "fields": config.AWARD_FIELDS, "limit": PAGE_SIZE,
            "paginationMode": "ITERATION"}
    notices, total = [], None
    while True:
        data = post(body)
        total = data.get("totalNoticeCount", total)
        page = data.get("notices", [])
        for notice in page:
            notice.pop("links", None)      # links to PDFs etc., not needed
        notices.extend(page)
        token = data.get("iterationNextToken")
        time.sleep(PAUSE_SECONDS)
        if not token or not page:
            break
        body["iterationNextToken"] = token
    return notices, total


def main():
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    for first, nxt in month_range(config.START_MONTH, config.END_MONTH):
        path = config.RAW_DIR / f"awards_{first:%Y-%m}.jsonl"
        if path.exists():
            print(f"{first:%Y-%m}: already downloaded, skipping")
            continue
        notices, total = download_month(first, nxt)
        with path.open("w", encoding="utf-8") as f:
            for notice in notices:
                f.write(json.dumps(notice, ensure_ascii=False) + "\n")
        print(f"{first:%Y-%m}: {len(notices)} notices (API says {total})")


if __name__ == "__main__":
    main()
