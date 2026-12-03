"""Central settings for the public tender project."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
FIGURES_DIR = ROOT / "reports" / "figures"

# TED search API (no key needed for searching)
TED_SEARCH_URL = "https://api.ted.europa.eu/v3/notices/search"

# Market definition: German buyers, IT services (CPV 72) and software (CPV 48)
BUYER_COUNTRY = "DEU"
CPV_FILTER = "(72* 48*)"

# eForms notices (with winners, bids and values) are only complete from 2024 on
START_MONTH = "2024-01"
END_MONTH = "2026-11"   # last full month

# Fields requested per contract award notice
AWARD_FIELDS = [
    "publication-number", "publication-date", "notice-type", "form-type",
    "procedure-type", "procedure-identifier", "title-proc", "title-lot",
    "tender-lot-identifier",
    "buyer-name", "buyer-city", "buyer-legal-type", "buyer-country", "buyer-identifier",
    "main-classification-proc", "classification-cpv", "contract-nature",
    "framework-agreement-lot", "award-criterion-type-lot", "place-of-performance-subdiv-lot",
    "estimated-value-proc", "estimated-value-cur-proc", "estimated-value-lot",
    "total-value", "total-value-cur", "result-value-lot",
    "tender-value", "tender-value-cur", "tender-value-lowest", "tender-value-highest",
    "received-submissions-type-code", "received-submissions-type-val",
    "winner-name", "winner-identifier", "winner-city", "winner-country", "winner-size",
    "winner-decision-date", "contract-conclusion-date",
]

# Open contract notices (tenders you can still bid on), see download_open.py
OPEN_FIELDS = ["publication-number", "publication-date", "notice-type", "procedure-identifier", "procedure-type",
               "title-proc", "description-proc", "buyer-name", "buyer-city", "buyer-legal-type",
               "main-classification-proc", "classification-cpv", "contract-nature", "framework-agreement-lot",
               "dps-usage-lot", "award-criterion-type-lot", "place-of-performance-subdiv-lot",
               "estimated-value-proc", "estimated-value-cur-proc", "estimated-value-lot",
               "framework-maximum-value-lot", "duration-period-value-lot", "duration-period-unit-lot",
               "deadline-receipt-tender-date-lot", "deadline-receipt-request-date-lot", "submission-url-lot"]
