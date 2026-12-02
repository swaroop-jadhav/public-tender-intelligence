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

## Decisions

| # | Decision | Alternatives considered | Reason |
|---|---|---|---|
| D1 | Use the TED Search API (v3) instead of the XML bulk download. | Monthly XML packages; OpenTender. | Returns the needed fields directly as JSON, no key needed, reproducible with one script. Rate limit handled with pauses and retries. |
| D2 | Store the cleaned data in DuckDB. | PostgreSQL; plain CSV. | Real SQL on a single file, no server to install, fast enough for millions of rows. |
| D3 | Match winning companies by normalised name (lower case, without legal form and punctuation). | Match by identifier. | The same company appears with different identifiers (VAT number, register number, city); names are more consistent. Unnamed winners get the most common name of their identifier. |
| D4 | Award value: notice total → sum of lot results → sum of winning tenders. | Notice total only. | Adds 483 notices with a value that the notice total misses. |
| D5 | Number of bids per notice = highest number of tenders received in any lot. | Sum over lots. | The same bidder often bids for several lots; summing would count them twice. |
| D6 | Clean buyer names with an alias table (`BUYER_ALIASES` in `build_warehouse.py`) for the largest buyers. | Use buyer identifiers; leave names as they are. | The same buyer appears under many spellings (the BMI procurement office under 5, one with the typo "Bundesexcelministerium"), and identifiers are unreliable (phone numbers, "1234"). The same office name can belong to different cities (Köln and Düsseldorf), so the city is part of the rule. |
| D7 | Label the business model of the top winners with two data rules: > 50% of wins in software = reseller, > 50% by direct award = software vendor, else IT services / consulting. | Manual classification from company websites. | Transparent and reproducible; matches what is publicly known about these companies. |
