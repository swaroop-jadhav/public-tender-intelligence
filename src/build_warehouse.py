"""Clean the raw TED award notices and load them into a DuckDB database.

Output: data/processed/tenders.duckdb with two tables
  awards         one row per contract award notice
  award_winners  one row per notice and winning company
"""
import json
import re

import duckdb
import pandas as pd

import config
import topics

MIN_PLAUSIBLE_VALUE = 1_000      # values below this are placeholders (0.01 EUR, 1 EUR, ...)

CPV_GROUPS = {
    "720": "IT services (general)", "721": "Hardware consultancy", "722": "Software programming & consultancy",
    "723": "Data services", "724": "Internet services", "725": "Computer-related services",
    "726": "Computer support & consultancy", "727": "Network services", "728": "Computer audit & testing",
    "729": "Back-up & catalogue conversion",
    "480": "Software (general)", "481": "Industry-specific software", "482": "Network & internet software",
    "483": "Office & productivity software", "484": "Business & transaction software",
    "485": "Communication & multimedia software", "486": "Database & operating software",
    "487": "Software utilities", "488": "Information systems & servers", "489": "Other software & systems",
}

BUYER_LEVEL = {   # eForms buyer legal type -> government level
    "cga": "Federal", "body-pl-cga": "Federal", "pub-undert-cga": "Federal", "org-sub-cga": "Federal",
    "ra": "State", "body-pl-ra": "State", "pub-undert-ra": "State", "org-sub-ra": "State",
    "la": "Municipal", "body-pl-la": "Municipal", "pub-undert-la": "Municipal",
    "body-pl": "Other public body", "pub-undert": "Public company", "org-sub": "Other public body",
    "grp-p-aut": "Joint procurement", "spec-rights-entity": "Other public body",
    "eu-ins-bod-ag": "EU institution", "int-org": "International org.", "def-cont": "Federal",
}

STATES = {
    "DE1": "Baden-Württemberg", "DE2": "Bayern", "DE3": "Berlin", "DE4": "Brandenburg", "DE5": "Bremen",
    "DE6": "Hamburg", "DE7": "Hessen", "DE8": "Mecklenburg-Vorpommern", "DE9": "Niedersachsen",
    "DEA": "Nordrhein-Westfalen", "DEB": "Rheinland-Pfalz", "DEC": "Saarland", "DED": "Sachsen",
    "DEE": "Sachsen-Anhalt", "DEF": "Schleswig-Holstein", "DEG": "Thüringen",
}

# Buyer master data: the same buyer appears under many spellings. (pattern, city or None, canonical name)
BUYER_ALIASES = [
    (r"beschaffungsamt des bmi", None, "Beschaffungsamt des BMI (BeschA)"),
    (r"itzbund|informationstechnikzentrum bund", None, "ITZBund"),
    (r"hessische zentrale für datenverarbeitung", None, "Hessische Zentrale für Datenverarbeitung (HZD)"),
    (r"bundesagentur für arbeit", None, "Bundesagentur für Arbeit"),
    (r"drv bund|deutsche rentenversicherung bund", None, "Deutsche Rentenversicherung Bund"),
    (r"bayerische[nms]? landesamt für steuern", None, "Bayerisches Landesamt für Steuern"),
    (r"it[ .-]?baden-württemberg|bitbw", None, "IT Baden-Württemberg (BITBW)"),
    (r"it\.niedersachsen", None, "IT.Niedersachsen"),
    (r"bundesamt für ausrüstung, informationstechnik", None, "BAAINBw (Bundeswehr procurement)"),
    (r"db systel", None, "DB Systel GmbH"),
    (r"max-planck-gesellschaft.*generalverwaltung", None, "Max-Planck-Gesellschaft (Generalverwaltung)"),
    (r"amt für recht, vergabe und versicherungen", "Düsseldorf", "Landeshauptstadt Düsseldorf"),
    (r"amt für recht, vergabe und versicherungen", "Köln", "Stadt Köln"),
]

LEGAL_FORMS = r"\b(gmbh|mbh|ag|se|kg|kgaa|co|ohg|gbr|ug|haftungsbeschränkt|ltd|limited|inc|llc|bv|b\.v|sa|s\.a|sarl|srl|spa|plc|ev|e\.v)\b"


def pick_text(value):
    """Multilingual field {'deu': [...]} or {'deu': '...'} -> German text (else the first language)."""
    if not value:
        return []
    texts = value.get("deu") or value.get("mul") or next(iter(value.values()))
    return texts if isinstance(texts, list) else [texts]


def canonical_buyer(name, city):
    lowered = name.lower()
    for pattern, alias_city, canonical in BUYER_ALIASES:
        if re.search(pattern, lowered) and (alias_city is None or alias_city == city):
            return canonical
    return name


def normalise_name(name):
    """Company name -> matching key: lower case, no legal form, no punctuation."""
    name = name.lower().replace("&", " ")
    name = re.sub(LEGAL_FORMS, " ", name)
    name = re.sub(r"[^a-z0-9äöüß ]", " ", name)
    return re.sub(r"\s+", " ", name).strip()


def to_number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def count_bids(notice):
    """Number of tenders received (max over lots), plus SME tenders."""
    codes = notice.get("received-submissions-type-code", [])
    values = [to_number(v) for v in notice.get("received-submissions-type-val", [])]
    if codes and len(codes) == len(values):
        tenders = [v for c, v in zip(codes, values) if c == "tenders" and v is not None]
        sme = [v for c, v in zip(codes, values) if c == "t-sme" and v is not None]
        return (max(tenders) if tenders else None), (max(sme) if sme else None)
    first = values[0] if values else None
    return first, None


def plausible_bids(bids, sme_bids):
    """An award notice has at least one bid, so 0 or negative counts are data errors (A6)."""
    if bids is None or bids < 1:
        return None, None
    if sme_bids is not None and (sme_bids < 0 or sme_bids > bids):
        sme_bids = None
    return bids, sme_bids


def notice_value(notice):
    """Total awarded value in EUR and where it came from.

    1. the notice total (total-value), if it is in EUR and not a placeholder
    2. otherwise the sum of the lot results (result-value-lot)
    3. otherwise the sum of the winning tenders (tender-value)
    """
    currency = (notice.get("total-value-cur") or ["EUR"])[0]
    total = to_number(notice.get("total-value"))
    if total is not None and currency == "EUR" and total >= MIN_PLAUSIBLE_VALUE:
        return total, "ok"
    for field, status in (("result-value-lot", "ok_from_lots"), ("tender-value", "ok_from_tenders")):
        parts = [to_number(v) for v in notice.get(field, [])]
        parts = [v for v in parts if v]
        if parts and sum(parts) >= MIN_PLAUSIBLE_VALUE:
            return sum(parts), status
    if total is not None and total < MIN_PLAUSIBLE_VALUE:
        return None, "placeholder"
    return None, "missing"


def parse_awards(notices):
    awards, winners = [], []
    for n in notices:
        nid = n["publication-number"]
        main_cpv = (n.get("main-classification-proc") or n.get("classification-cpv") or [""])[0]
        legal = (n.get("buyer-legal-type") or [None])[0]
        nuts = (n.get("place-of-performance-subdiv-lot") or [""])[0]
        buyer_raw = (pick_text(n.get("buyer-name")) or [""])[0]
        buyer_city = (pick_text(n.get("buyer-city")) or [""])[0]
        buyer = canonical_buyer(buyer_raw, buyer_city)
        bids, sme_bids = plausible_bids(*count_bids(n))
        value, value_status = notice_value(n)
        estimate = to_number(n.get("estimated-value-proc"))
        natures = sorted(set(n.get("contract-nature", [])))
        frameworks = set(n.get("framework-agreement-lot", [])) - {"none"}
        criteria = set(n.get("award-criterion-type-lot", []))
        winner_ids = n.get("winner-identifier", [])

        awards.append({
            "notice_id": nid,
            "publication_date": n["publication-date"][:10],
            "contract_date": ((n.get("contract-conclusion-date") or [""])[0][:10] or None),
            "title": (pick_text(n.get("title-proc")) or pick_text(n.get("title-lot")) or [""])[0],
            "buyer_name": buyer,
            "buyer_name_raw": buyer_raw,
            "buyer_key": normalise_name(buyer),
            "buyer_city": buyer_city,
            "buyer_legal_type": legal,
            "buyer_level": BUYER_LEVEL.get(legal, "Other / unknown"),
            "main_cpv": main_cpv,
            "cpv_group": main_cpv[:3],
            "cpv_group_name": CPV_GROUPS.get(main_cpv[:3], "Other (IT is a side code)"),
            "market": "IT services" if main_cpv.startswith("72") else
                      "Software" if main_cpv.startswith("48") else "Other",
            "contract_nature": "+".join(natures),
            "procedure_type": n.get("procedure-type") or "unknown",
            "is_framework": bool(frameworks),
            "price_only": criteria == {"price"},
            "n_lots": max(len(n.get("tender-lot-identifier", [])), 1),
            "n_winners": len(winner_ids),
            "nuts_code": nuts,
            "state": STATES.get(nuts[:3], "Other / unknown"),
            "bids": bids,
            "sme_bids": sme_bids,
            "value_eur": value,
            "value_status": value_status,
            "estimated_value_eur": estimate if estimate and estimate >= MIN_PLAUSIBLE_VALUE else None,
        })

        names = pick_text(n.get("winner-name"))
        sizes = n.get("winner-size", [])
        cities = n.get("winner-city", [])
        countries = n.get("winner-country", [])
        for i, wid in enumerate(winner_ids):
            name = names[i] if len(names) == len(winner_ids) else (names[0] if len(names) == 1 else "")
            size = sizes[i] if len(sizes) == len(winner_ids) else None
            winners.append({
                "notice_id": nid,
                "winner_identifier": wid,
                "winner_name": name,
                "winner_key": normalise_name(name) if name else f"id:{wid}",
                "winner_city": cities[i] if len(cities) == len(winner_ids) else None,
                "winner_country": countries[i] if len(countries) == len(winner_ids) else None,
                "winner_size": size,
                "is_sme": size in ("micro", "small", "medium", "sme") if size else None,
            })
    return pd.DataFrame(awards), pd.DataFrame(winners)


def main():
    notices = []
    for path in sorted(config.RAW_DIR.glob("awards_*.jsonl")):
        with path.open(encoding="utf-8") as f:
            notices.extend(json.loads(line) for line in f)
    print(f"Raw notices: {len(notices):,}")

    awards, winners = parse_awards(notices)
    awards = awards.drop_duplicates("notice_id")
    winners = winners.drop_duplicates(["notice_id", "winner_key"])
    awards["publication_date"] = pd.to_datetime(awards["publication_date"])
    awards["contract_date"] = pd.to_datetime(awards["contract_date"], errors="coerce")

    # A winner identifier can appear with and without a name: use the most common name per identifier
    named = winners[winners["winner_name"] != ""]
    best_name = named.groupby("winner_identifier")["winner_key"].agg(lambda s: s.mode().iat[0])
    unnamed = winners["winner_name"] == ""
    winners.loc[unnamed, "winner_key"] = winners.loc[unnamed, "winner_identifier"].map(best_name) \
        .fillna(winners.loc[unnamed, "winner_key"])
    display = named.groupby("winner_key")["winner_name"].agg(lambda s: s.mode().iat[0])
    winners["winner_display_name"] = winners["winner_key"].map(display).fillna(winners["winner_key"])

    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    db_path = config.PROCESSED_DIR / "tenders.duckdb"
    db_path.unlink(missing_ok=True)
    con = duckdb.connect(str(db_path))
    con.execute("CREATE TABLE awards AS SELECT * FROM awards")
    con.execute("CREATE TABLE award_winners AS SELECT * FROM winners")
    award_topics = pd.DataFrame(
        [(nid, t) for nid, title in zip(awards["notice_id"], awards["title"]) for t in topics.topics_for(title)],
        columns=["notice_id", "topic"],
    )
    con.execute("CREATE TABLE award_topics AS SELECT * FROM award_topics")
    con.close()

    print(f"awards:        {len(awards):,} rows")
    print(f"award_winners: {len(winners):,} rows")
    print(f"award_topics:  {len(award_topics):,} rows")
    print("value status:", awards["value_status"].value_counts().to_dict())
    print("market:", awards["market"].value_counts().to_dict())
    print(f"Saved {db_path}")


if __name__ == "__main__":
    main()
