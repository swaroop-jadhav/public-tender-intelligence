# Public Tender Market Intelligence: where should an IT consultancy bid?

🔗 **Live dashboard:** [public-tender-intelligence.streamlit.app](https://public-tender-intelligence.streamlit.app)

Business analytics on **10,421 real contract awards** of German public buyers for IT services and software (TED, Jan 2024 – Nov 2026), plus a weekly pipeline that ranks the tenders that are **open right now**.

![Bid list in the dashboard](reports/figures/dashboard_bid_list.png)

## The business question

German federal, state and municipal buyers award about 3,500 IT and software contracts per year above the EU thresholds. For a mid-size IT consultancy this is a big and stable market, but every offer costs days of senior time and most offers are lost.

I took the view of the **head of public-sector sales at a mid-size IT consultancy in Baden-Württemberg** (the company is made up, all data is real) and asked:

1. How big is the market, and how good is the data?
2. How strong is the competition, and where can a mid-size company win?
3. Who are the competitors and the buyers?
4. **Which topics and which buyers should we focus on?**
5. **Which of today's open tenders should we look at first?**

## The answer in short

- **Competition is weaker than expected.** One in four open tenders gets only one bid, and in software it's one in three. SMEs win 56% of all contracts, and per bid they win as often as large companies.
- **Focus on cloud/operations and software development.** They are the two most attractive topics (scores 0.74 and 0.71). They stay in the top 3 under most of 2,000 random weightings of the criteria. IT security is the best third topic.
- **Don't compete in consulting & staffing.** It is the third-largest topic but the most crowded one (win chance 36% per bid). Data, BI & AI is small and crowded, and works best as part of platform projects.
- **Healthcare IT fell by 46% in 2026**: the hospital digitalisation funding (KHZG) has ended.
- **Best buyers:** among the key accounts, Techniker Krankenkasse and HZD (Hessen). Among mid-size buyers, SWM Services, DLR, Bundesdruckerei, DB Systel and Charité. BeschA buys the most but rarely changes suppliers. A BW company should bid nationwide.
- **Run it weekly.** On 3 Dec 2026, 264 open tenders were relevant, and 37% of them closed within 10 days (the pre-Christmas rush).

## Data

| Source | What I use | Access |
|---|---|---|
| [TED Search API v3](https://docs.ted.europa.eu/api/latest/search.html) | Contract award notices (winners, number of bids, values) and open contract notices (deadlines, estimated values) | Anonymous, no key |

- **Market:** buyer country Germany, main CPV code 72 (IT services) or 48 (software), eForms notices since January 2024.
- I first planned to use the national OCDS data, but switched to TED because its API returns winners, number of bids and values directly as JSON, with one script and no key (decision D1 in the [assumptions log](docs/assumptions_log.md)).
- The download is one script and reproducible: 35 monthly files with 11,829 notices, every month checked against the API count.

## Approach

```
TED API ──► download_awards.py ──► data/raw/*.jsonl ──► build_warehouse.py ──► DuckDB (awards, winners, topics) + SQL views
                                                                                        │
                                              notebooks 01–04 (market, competition, players, scoring)
                                                                                        │
TED API ──► download_open.py ──► open tenders ──► score_open.py ──► bid list ──► export_dashboard.py ──► Streamlit dashboard
```

The real-world data needed most of the work:
- Values below €1,000 are placeholders (19% of notices).
- Bid counts of 0 or −1 are data errors.
- The same buyer appears under many spellings (the BMI procurement office alone under 5, one with the typo "Bundesexcelministerium").
- Framework values are only ceilings.
- Changed tenders are published again under a new notice number.

Every decision is written down with its reason and impact in [`docs/assumptions_log.md`](docs/assumptions_log.md).

## Findings

### 01 · Data quality and market size
[Notebook](notebooks/01_data_quality_and_market.ipynb)

- **Data coverage:** winners are known for 88% of notices, the number of bids for 81%, but a usable value for only 45%.
- **Market size:** about 3,500–3,750 contracts per year, stable to slightly growing.
- **Contract size:** a typical single contract is worth €410–470k.
- **December peak:** December has 17% of all contract signings, 2.3× an average month.

![Contract month](reports/figures/01_D_contract_month.png)

### 02 · Competition
[Notebook](notebooks/02_competition.ipynb)

- **Bids:** 2 per contract in the median. 44% of contracts have a single bid, but most of these are direct awards.
- **Open procedures:** 27% still get only one bid.
- **Software vs. IT services:** software tenders get a single bid in 32% of cases, IT services in 22%. Price-only tenders also get fewer bids.
- **SMEs:** they win 56% of contracts and 29% of the value. Their share falls from 73% (< €250k) to 39% (> €5M).

![SME share by contract size](reports/figures/02_C_sme_share_by_size.png)

### 03 · Competitors and buyers
[Notebook](notebooks/03_competitors_and_buyers.ipynb)

- **Competitors:** 4,681 winning companies; the top 10 win only 13% (HHI 27). The top winners by count are resellers (SVA, SoftwareONE, Bechtle), not consultancies.
- **Incumbents:** they have an advantage but no lock-in. In open procedures 20% of awards went to a supplier the buyer had used before.
- **Buyers:** 2,701 buyers. Some award almost everything directly (Bundeswehr procurement 90%), others tender almost everything openly (Dataport, HZD).

### 04 · Opportunity scoring
[Notebook](notebooks/04_opportunity_scoring.ipynb)

**Topics.** CPV codes are too broad, so I classified the titles into 12 business topics with keyword rules ([`src/topics.py`](src/topics.py)). A hand check of 40 titles found about 87% correct.

Each topic is scored on six criteria:

| Criterion | Weight |
|---|---|
| Market size | 25% |
| Win chance per bid | 20% |
| Openly tendered | 15% |
| SME share | 15% |
| Deal size €250k–5M | 15% |
| Growth | 10% |

Each criterion is turned into a percentile rank before weighting. 2,000 random weightings test how much the result depends on my weights.

![Topic scores](reports/figures/04_B_topic_scores.png)

**Buyers.** Buyers are scored the same way, plus a **new-supplier rate** (how often a buyer gives work to a company it hasn't used before). They are scored in two groups, because big buyers naturally re-use more suppliers.

![Target buyers](reports/figures/04_E_target_buyers.png)

### 05 · Live opportunities
[Notebook](notebooks/05_live_opportunities.ipynb)

The open tenders of 3 Dec 2026:
- **Cleaning:** 483 notices, 405 tenders after removing republished versions.
- **Relevant:** 264 are relevant for a consultancy.
- **Ranking:** priority = 40% topic score + 30% buyer score + 15% deal size fit + 15% time to prepare.
- **Target buyers:** 15 of the 26 target buyers have open tenders right now.

![Deadlines](reports/figures/05_C_deadlines.png)

## Dashboard

Online: [public-tender-intelligence.streamlit.app](https://public-tender-intelligence.streamlit.app) · locally: `streamlit run dashboard/app.py`

The dashboard has four tabs:
- **Market:** KPIs, monthly trend and regions.
- **Where to bid:** move the weight sliders and the topic ranking updates live.
- **Target buyers:** filter by group and federal state.
- **Bid list:** filter by days left, topic, state and target buyers, with links to TED and a CSV download.

![Where to bid](reports/figures/dashboard_where_to_bid.png)

## How to run it

```
python -m venv .venv
.venv\Scripts\activate            # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt

python src/download_awards.py     # takes a while: the API is rate-limited
python src/build_warehouse.py
# run notebooks 01–05 (04 writes the topic and buyer scores)

python src/download_open.py       # weekly: open tenders
python src/score_open.py
python src/export_dashboard.py
streamlit run dashboard/app.py
```

## Repository structure

```
src/            download, warehouse, topic rules, scoring, bid list, dashboard export
sql/views.sql   analysis views on top of the DuckDB tables
notebooks/      01–05, each with questions, interpretation and key findings
dashboard/      Streamlit app + small aggregated data files
reports/figures all charts
docs/           assumptions and decision log
```

## Limitations

- TED only covers tenders above the EU thresholds (roughly €140k–220k for services). Smaller tenders, which matter for SMEs and municipalities, are missing.
- Only 45% of awards have a usable value, so value figures are based on a subset. Counts use all notices.
- Topics come from keyword rules: about a quarter of titles stay unclassified, and about one in ten classifications is wrong.
- "Win chance" assumes all bidders are equal, and the new-supplier rate only has 2024 as history.
- The bid-list priority can't be validated yet. When the award notices for today's open tenders appear, I can check whether high-priority tenders really had fewer bids.

## What I would do next

- Validate the bid list against the awards of the same tenders (spring 2027).
- Add the national below-threshold data (Datenservice Öffentlicher Einkauf, OCDS) for smaller tenders.
- Predict re-tenders from contract durations, so sales can contact buyers before the next tender is published.

---
**Swaroop Jadhav** · MSc Machine Learning & Data Analytics, Hochschule Aalen
