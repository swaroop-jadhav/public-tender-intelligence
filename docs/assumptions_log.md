# Assumptions & Decision Log

Assumptions and decisions made during the analysis, with the reason and the impact if an assumption is wrong.

## Assumptions

| # | Assumption | Why | Impact if wrong |
|---|---|---|---|
| A1 | The market is German public buyers buying IT services (CPV 72) or software (CPV 48). Notices whose *main* CPV is something else (hardware, construction, 1,408 notices) are kept in the database but excluded from the market figures. | These notices only list IT as a side code; the main purchase is something else. | Market size would be overstated by ~12% if they were counted. |
| A2 | Period: January 2024 – November 2026, contract award notices only. | Only the eForms notices (mandatory since late 2023) contain winners, number of bids and award values in structured form. | Older years would need a separate parser for the old TED XML format. |
| A3 | Award values below €1,000 are placeholders (e.g. €0.01, €1) and are treated as missing. | 2,199 notices (19%) carry such values; no real IT contract above the EU threshold costs €1. | Value statistics are based on the ~47% of notices with a plausible value. Counts use all notices. |
| A4 | When a notice has several winners, its value is split equally between them for market shares. | The search API does not link each winner to its lot value. | Shares of companies that win the large lots of multi-lot notices are understated. |
| A5 | Framework agreement values are maximum ceilings, not actual spend. | Buyers publish the maximum volume of the framework. | Frameworks are analysed separately so they don't inflate the market size. |
| A6 | A reported number of bids of 0 or below is a data error and treated as missing (416 notices). The same for SME bids that are negative or higher than all bids. | An awarded contract must have at least one bid. Found while building the scores in notebook 04; notebooks 01–03 were re-run (single-bid share 42% → 44%). | Bid statistics are based on 81% of notices instead of 86%. |
| A7 | New-supplier rate of a buyer = share of its tendered 2025–26 contracts won by a company it had not awarded before within the data (2024 = history only). | There is no supplier history before 2024 in eForms. | Overstated for buyers that bought little in 2024, so mid-size buyer rankings are less certain than key account rankings. |
| A8 | Open tenders: a changed tender is republished with the same procedure id, only the newest version is kept. Deadlines more than a year away or dynamic purchasing systems are standing systems, not single tenders. | 78 of 483 notices in the first snapshot were republished versions. | Duplicates in the bid list; permanent systems ranked like normal tenders. |

## Decisions

| # | Decision | Alternatives considered | Reason |
|---|---|---|---|
| D1 | Use the TED Search API (v3) instead of the XML bulk download. | Monthly XML packages; OpenTender. | Returns the needed fields directly as JSON, no key needed, reproducible with one script. Rate limit handled with pauses and retries. |
| D2 | Store the cleaned data in DuckDB. | PostgreSQL; plain CSV. | Real SQL on a single file, no server to install, fast enough for millions of rows. |
| D3 | Match winning companies by normalised name (lower case, without legal form and punctuation). | Match by identifier. | The same company appears with different identifiers (VAT number, register number, city); names are more consistent. Unnamed winners get the most common name of their identifier. |
| D4 | Award value: notice total → sum of lot results → sum of winning tenders. | Notice total only. | Adds 483 notices with a value that the notice total misses. |
| D5 | Number of bids per notice = highest number of tenders received in any lot. | Sum over lots. | The same bidder often bids for several lots; summing would count them twice. |
| D6 | Clean buyer names with an alias table (`BUYER_ALIASES` in `build_warehouse.py`) for the largest buyers. | Use buyer identifiers; leave names as they are. | The same buyer appears under many spellings (the BMI procurement office under 5, one with the typo "Bundesexcelministerium"), and identifiers are unreliable (phone numbers, "1234"). The same office name can belong to different cities (Köln and Düsseldorf), so the city is part of the rule. DB Systel and the Max Planck head office were added in notebook 04. |
| D7 | Label the business model of the top winners with two data rules: > 50% of wins in software = reseller, > 50% by direct award = software vendor, else IT services / consulting. | Manual classification from company websites. | Transparent and reproducible; matches what is publicly known about these companies. |
| D8 | Classify tenders into 12 business topics with keyword rules on the title (`src/topics.py`); a notice can have several topics. | CPV codes; a machine learning text classifier. | CPV codes are too general (a third of notices are just "IT services" or "software"). There are no labelled examples to train a model, and a sales team can read and change keywords. Hand check of 40 random titles: ~87% correct, 26% of notices unclassified. |
| D9 | Score topics and buyers with weighted percentile ranks (`src/scoring.py`) and test the weights with 2,000 random weightings. | Weighted raw values (min-max); a single fixed ranking. | Percentile ranks stop one extreme value from dominating and are easy to explain. The random-weights test shows which conclusions don't depend on my judgement. |
| D10 | Licences & maintenance, hardware and broadband networks are excluded from the topic scoring (not consultancy work; broadband was first mixed into cloud & operations and found in notebook 05). Buyers are scored in two groups: key accounts (≥ 15 tendered contracts per year) and mid-size buyers. | One list for all buyers. | A consultancy doesn't sell licences. Scored together, big buyers lose on the new-supplier rate just because they already know many suppliers. |
| D11 | Bid list priority = 40% topic score + 30% buyer score + 15% deal size fit + 15% time to bid; missing parts count as 0.5 (`src/score_open.py`). | Ranking by deadline only; excluding tenders with missing data. | Uses the results of notebook 04 directly. Only about a quarter of open tenders have a buyer score or a value, so excluding them would hide most of the market. |
