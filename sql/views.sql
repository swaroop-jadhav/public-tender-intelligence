-- Analysis views on top of the cleaned tables (awards, award_winners).
-- Run by src/db.py every time a notebook connects, so the views always match this file.

-- The market: notices whose MAIN purchase is IT services (CPV 72) or software (CPV 48)
CREATE OR REPLACE VIEW market AS
SELECT
    *,
    year(publication_date)                      AS year,
    date_trunc('month', publication_date)       AS month,
    procedure_type = 'neg-wo-call'              AS is_direct_award,
    bids = 1                                    AS single_bid,
    CASE WHEN bids IS NULL THEN 'unknown'
         WHEN bids = 1     THEN '1'
         WHEN bids <= 3    THEN '2-3'
         WHEN bids <= 5    THEN '4-5'
         ELSE '6+' END                          AS bids_bucket,
    CASE WHEN value_eur IS NULL     THEN 'unknown'
         WHEN value_eur < 250000    THEN '< 250k'
         WHEN value_eur < 1000000   THEN '250k - 1M'
         WHEN value_eur < 5000000   THEN '1M - 5M'
         ELSE '5M +' END                        AS value_bucket
FROM awards
WHERE market <> 'Other';

-- One row per won contract and winning company, with the company's share of the value
CREATE OR REPLACE VIEW market_wins AS
SELECT
    m.*,
    w.winner_identifier,
    w.winner_key,
    w.winner_display_name,
    w.winner_city,
    w.winner_country,
    w.winner_size,
    w.is_sme,
    m.value_eur / greatest(m.n_winners, 1)      AS value_share_eur
FROM award_winners w
JOIN market m USING (notice_id);

-- One row per notice and topic (a notice can have several topics, or none)
CREATE OR REPLACE VIEW market_topics AS
SELECT m.*, t.topic FROM market m JOIN award_topics t USING (notice_id);
