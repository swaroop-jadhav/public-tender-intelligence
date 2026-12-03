"""Export small, aggregated CSV files for the Streamlit dashboard (dashboard/data/).

The raw data and the DuckDB file are not in git (too big), so the dashboard reads
these aggregates instead. That way it also runs on Streamlit Community Cloud.

Usage:  python src/export_dashboard.py      (after the notebooks 04 and score_open.py)
"""
import shutil

import pandas as pd

import config
import db

OUT = config.ROOT / "dashboard" / "data"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    con = db.connect()

    monthly = con.sql("""
        SELECT month, market,
               count(*)                                                       AS contracts,
               count(*) FILTER (WHERE NOT is_direct_award)                    AS tendered,
               count(*) FILTER (WHERE NOT is_direct_award AND single_bid)     AS tendered_single_bid,
               count(*) FILTER (WHERE NOT is_direct_award AND bids IS NOT NULL) AS tendered_with_bids,
               sum(value_eur) FILTER (WHERE NOT is_framework)                 AS value_eur_non_framework
        FROM market GROUP BY 1, 2 ORDER BY 1, 2
    """).df()
    monthly.to_csv(OUT / "market_monthly.csv", index=False)

    topic_years = con.sql("""
        SELECT topic, year, count(*) AS contracts, count(*) FILTER (WHERE NOT is_direct_award) AS tendered
        FROM market_topics GROUP BY 1, 2 ORDER BY 1, 2
    """).df()
    topic_years.to_csv(OUT / "topic_years.csv", index=False)

    states = con.sql("""
        SELECT state, count(*) AS contracts,
               count(*) FILTER (WHERE NOT is_direct_award) AS tendered,
               avg(single_bid::INT) FILTER (WHERE procedure_type = 'open') AS open_single_bid_share
        FROM market WHERE state <> 'Other / unknown' GROUP BY 1 ORDER BY 2 DESC
    """).df()
    states.to_csv(OUT / "states.csv", index=False)

    for name in ["topic_scores.csv", "buyer_scores.csv"]:
        shutil.copy(config.PROCESSED_DIR / name, OUT / name)

    open_tenders = pd.read_csv(config.PROCESSED_DIR / "open_tenders_scored.csv")
    snapshot = sorted(config.RAW_DIR.glob("open_*.jsonl"))[-1].stem.replace("open_", "")
    open_tenders["snapshot_date"] = snapshot
    open_tenders.drop(columns=["procedure_id", "submission_url"]).to_csv(OUT / "open_tenders.csv", index=False)

    print(f"Dashboard data written to {OUT}")
    for path in sorted(OUT.glob("*.csv")):
        print(f"  {path.name:24s} {path.stat().st_size / 1024:6.0f} KB")


if __name__ == "__main__":
    main()
