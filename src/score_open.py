"""Rank the tenders that are open today: the weekly bid list.

Reads the newest data/raw/open_YYYY-MM-DD.jsonl (from download_open.py), cleans it,
adds topics, and scores every tender with the topic and buyer scores from notebook 04.

Usage:  python src/score_open.py        -> data/processed/open_tenders_scored.csv
"""
import json
from datetime import date

import pandas as pd

import config
import topics
from build_warehouse import STATES, canonical_buyer, normalise_name, pick_text, to_number

NOT_OUR_BUSINESS = {"Licences & maintenance", "Hardware & devices", "Broadband networks"}
MIN_PLAUSIBLE_VALUE = 1_000
STANDING_DAYS = 365          # deadlines further away than this are standing systems (e.g. DPS), not single tenders
PRIORITY_WEIGHTS = {"topic_score": 0.40, "buyer_score": 0.30, "deal_fit": 0.15, "time_to_bid": 0.15}


def latest_snapshot():
    files = sorted(config.RAW_DIR.glob("open_*.jsonl"))
    if not files:
        raise FileNotFoundError("No open_*.jsonl found. Run python src/download_open.py first.")
    return files[-1]


def next_deadline(notice, today):
    """Earliest deadline that is still in the future (lots can have different deadlines)."""
    candidates = []
    for field, kind in [("deadline-receipt-tender-date-lot", "offer"), ("deadline-receipt-request-date-lot", "request")]:
        for value in notice.get(field, []):
            day = date.fromisoformat(value[:10])
            if day >= today:
                candidates.append((day, kind))
    return min(candidates) if candidates else (None, None)


def estimated_value(notice):
    if notice.get("estimated-value-cur-proc", "EUR") != "EUR":
        return None
    value = to_number(notice.get("estimated-value-proc"))
    if value is None:
        lots = [to_number(v) for v in notice.get("estimated-value-lot", [])]
        lots = [v for v in lots if v is not None]
        value = sum(lots) if lots else None
    return value if value is not None and value >= MIN_PLAUSIBLE_VALUE else None


def parse_open(path, today):
    rows = []
    for line in path.open(encoding="utf-8"):
        n = json.loads(line)
        deadline, deadline_type = next_deadline(n, today)
        main_cpv = (n.get("main-classification-proc") or n.get("classification-cpv") or [""])[0]
        buyer_raw = (pick_text(n.get("buyer-name")) or [""])[0]
        city = (pick_text(n.get("buyer-city")) or [""])[0]
        buyer = canonical_buyer(buyer_raw, city)
        title = (pick_text(n.get("title-proc")) or [""])[0]
        description = (pick_text(n.get("description-proc")) or [""])[0]
        # Same title rules as for the awards; only if the title says nothing, look at the description
        tender_topics = topics.topics_for(title)
        topic_source = "title" if tender_topics else "description"
        if not tender_topics:
            tender_topics = topics.topics_for(description)
        nuts = (n.get("place-of-performance-subdiv-lot") or [""])[0]
        dps = set(n.get("dps-usage-lot", [])) - {"none"}
        rows.append({
            "notice_id": n["publication-number"],
            "procedure_id": n.get("procedure-identifier"),
            "publication_date": date.fromisoformat(n["publication-date"][:10]),
            "title": title,
            "buyer_name": buyer,
            "buyer_key": normalise_name(buyer),
            "buyer_city": city,
            "state": STATES.get(nuts[:3], "Other / unknown"),
            "market": "IT services" if main_cpv.startswith("72") else "Software" if main_cpv.startswith("48") else "Other",
            "procedure_type": n.get("procedure-type"),
            "is_framework": bool(set(n.get("framework-agreement-lot", [])) - {"none"}),
            "is_dps": bool(dps),
            "price_only": set(n.get("award-criterion-type-lot", [])) == {"price"},
            "estimated_value_eur": estimated_value(n),
            "deadline": deadline,
            "deadline_type": deadline_type,
            "topics": tender_topics,
            "topic_source": topic_source if tender_topics else None,
            "url": f"https://ted.europa.eu/en/notice/-/detail/{n['publication-number']}",
            "submission_url": (n.get("submission-url-lot") or [None])[0],
        })
    df = pd.DataFrame(rows)
    df["days_left"] = (pd.to_datetime(df["deadline"]) - pd.Timestamp(today)).dt.days
    return df


def classify(df):
    """Why a tender is (not) on the bid list. The first matching reason wins."""
    def reason(row):
        if row["market"] == "Other":
            return "IT only a side code"
        if row["is_dps"] or row["days_left"] > STANDING_DAYS:
            return "Standing system (DPS)"
        if row["topics"] and set(row["topics"]) <= NOT_OUR_BUSINESS:
            return "Licences, hardware, broadband"
        return "Bid list"
    df["status"] = df.apply(reason, axis=1)
    return df


def deduplicate(df):
    """A changed tender is published again with the same procedure id: keep the newest version."""
    return df.sort_values("publication_date").drop_duplicates("procedure_id", keep="last")


def add_scores(df, topic_scores, buyer_scores):
    topic_score = topic_scores.set_index("topic")["score"]
    df["topic_score"] = df["topics"].map(
        lambda ts: max((topic_score[t] for t in ts if t in topic_score), default=None))
    df["buyer_score"] = df["buyer_key"].map(buyer_scores.set_index("buyer_key")["score"])
    df["buyer_tier"] = df["buyer_key"].map(buyer_scores.set_index("buyer_key")["tier"])
    value = df["estimated_value_eur"]
    df["deal_fit"] = value.between(250_000, 5_000_000).astype(float).where(value.notna())
    # Preparing a good offer takes about three weeks
    df["time_to_bid"] = pd.cut(df["days_left"], [-1, 9, 20, 10_000], labels=[0.0, 0.5, 1.0]).astype(float)
    # Missing information counts as average (0.5), so a tender is not punished for an empty field
    parts = df[list(PRIORITY_WEIGHTS)].fillna(0.5)
    df["priority"] = sum(parts[c] * w for c, w in PRIORITY_WEIGHTS.items())
    return df


def build_bid_list(today=None):
    today = today or date.today()
    path = latest_snapshot()
    df = deduplicate(parse_open(path, today))
    df = classify(df)
    df = add_scores(df, pd.read_csv(config.PROCESSED_DIR / "topic_scores.csv"),
                    pd.read_csv(config.PROCESSED_DIR / "buyer_scores.csv"))
    return df.sort_values("priority", ascending=False), path


def main():
    df, path = build_bid_list()
    out = config.PROCESSED_DIR / "open_tenders_scored.csv"
    df.assign(topics=df["topics"].str.join(", ")).to_csv(out, index=False, float_format="%.3f")
    print(f"{path.name}: {len(df)} open tenders, {(df['status'] == 'Bid list').sum()} on the bid list -> {out}")


if __name__ == "__main__":
    main()
