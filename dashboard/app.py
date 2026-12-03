"""Public Tender Market Intelligence: dashboard for a public-sector sales team.

Run locally:  streamlit run dashboard/app.py
"""
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA = Path(__file__).parent / "data"
BLUE, ORANGE, GREEN, GREY = "#2a78d6", "#eb6834", "#1baf7a", "#898781"
DEFAULT_WEIGHTS = {"awards_per_year": 25, "win_chance": 20, "open_access": 15,
                   "sme_share": 15, "deal_fit": 15, "growth": 10}
LABELS = {"awards_per_year": "Market size", "win_chance": "Win chance per bid", "open_access": "Openly tendered",
          "sme_share": "SME-friendly", "deal_fit": "Deal size €250k–5M", "growth": "Growth 2026"}

st.set_page_config(page_title="Public IT Tender Intelligence", layout="wide")


@st.cache_data
def load():
    monthly = pd.read_csv(DATA / "market_monthly.csv", parse_dates=["month"])
    topics = pd.read_csv(DATA / "topic_scores.csv")
    topic_years = pd.read_csv(DATA / "topic_years.csv")
    buyers = pd.read_csv(DATA / "buyer_scores.csv")
    states = pd.read_csv(DATA / "states.csv")
    tenders = pd.read_csv(DATA / "open_tenders.csv", parse_dates=["deadline", "publication_date"])
    tenders["topics"] = tenders["topics"].fillna("")
    return monthly, topics, topic_years, buyers, states, tenders


def as_percent(df, cols):
    """Shares 0–1 -> 0–100 for display with whole numbers."""
    df = df.copy()
    df[cols] = df[cols] * 100
    return df


def pct(label):
    return st.column_config.NumberColumn(label, format="%.0f%%")


def weighted_score(metrics, weights):
    """Same method as src/scoring.py: percentile rank per criterion, then weighted average."""
    total = sum(weights.values()) or 1
    ranks = metrics[list(weights)].rank(pct=True).fillna(0.5)
    return sum(ranks[c] * w for c, w in weights.items()) / total


monthly, topics, topic_years, buyers, states, tenders = load()
snapshot = tenders["snapshot_date"].iat[0]

st.title("Where should we bid? German public IT tenders")
st.caption("Contract award notices of German public buyers for IT services (CPV 72) and software (CPV 48) "
           "on TED, January 2024 – November 2026, plus the tenders open on "
           f"{pd.Timestamp(snapshot):%d %B %Y}. Project by Swaroop Jadhav.")

tab_market, tab_topics, tab_buyers, tab_bids = st.tabs(["Market", "Where to bid", "Target buyers", "Bid list"])

# ---------------------------------------------------------------- Market
with tab_market:
    total = monthly["contracts"].sum()
    tendered = monthly["tendered"].sum()
    single = monthly["tendered_single_bid"].sum() / monthly["tendered_with_bids"].sum()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Awarded contracts", f"{total:,}")
    c2.metric("Per year", f"{total / (35 / 12):,.0f}")
    c3.metric("Openly or competitively tendered", f"{tendered / total:.0%}")
    c4.metric("Tendered contracts with only one bid", f"{single:.0%}")

    per_month = monthly.groupby(["month", "market"], as_index=False)["contracts"].sum()
    line = alt.Chart(per_month).mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=30)).encode(
        x=alt.X("month:T", title=None),
        y=alt.Y("contracts:Q", title="Contracts per month"),
        color=alt.Color("market:N", title=None, scale=alt.Scale(range=[BLUE, ORANGE]),
                        legend=alt.Legend(orient="top-left")),
        tooltip=[alt.Tooltip("month:T", format="%b %Y"), "market:N", "contracts:Q"],
    ).properties(height=320, title="Awarded contracts per month (December peaks: Dezemberfieber)")
    st.altair_chart(line, width="stretch")

    left, right = st.columns(2)
    with left:
        bars = alt.Chart(states).mark_bar(color=BLUE, cornerRadiusEnd=3).encode(
            x=alt.X("contracts:Q", title="Contracts 2024–2026"),
            y=alt.Y("state:N", sort="-x", title=None, axis=alt.Axis(labelLimit=200, labelOverlap=False)),
            tooltip=["state", "contracts", "tendered"],
        ).properties(height=26 * len(states), title="Contracts by federal state")
        st.altair_chart(bars, width="stretch")
    with right:
        st.markdown("**What this market looks like**")
        st.markdown(
            "- About 3,500 IT contracts per year above the EU thresholds, 30% of them frameworks.\n"
            "- Competition is weak: about one in four open tenders gets only one bid.\n"
            "- SMEs win 56% of contracts but only 29% of the value; their sweet spot is €250k–5M.\n"
            "- The top 10 suppliers win only 13% of contracts: the market is fragmented.\n"
            "- 17% of contracts are signed in December, more than twice the monthly average.\n\n"
            "Details and method: notebooks 01–03 in the repository."
        )

# ---------------------------------------------------------------- Topics
with tab_topics:
    st.markdown("Which kind of work is the most attractive for a mid-size IT consultancy? Topics come from the "
                "tender titles (keyword rules). Licences, hardware and broadband are left out. "
                "**Change the weights to see how the ranking reacts.**")
    cols = st.columns(len(DEFAULT_WEIGHTS))
    weights = {k: cols[i].slider(LABELS[k], 0, 50, v, step=5, key=f"w_{k}")
               for i, (k, v) in enumerate(DEFAULT_WEIGHTS.items())}
    scored = topics.copy()
    scored["your_score"] = weighted_score(scored, weights)
    scored = scored.sort_values("your_score", ascending=False)

    chart = alt.Chart(scored).mark_bar(cornerRadiusEnd=3).encode(
        x=alt.X("your_score:Q", title="Opportunity score (0–1)", scale=alt.Scale(domain=[0, 1])),
        y=alt.Y("topic:N", sort="-x", title=None, axis=alt.Axis(labelLimit=260)),
        color=alt.condition(alt.datum.your_score >= scored["your_score"].iloc[2], alt.value(BLUE), alt.value(GREY)),
        tooltip=["topic", alt.Tooltip("your_score:Q", format=".2f"), alt.Tooltip("score:Q", title="default", format=".2f")],
    ).properties(height=320, title="Topic ranking with your weights (top 3 in blue)")
    st.altair_chart(chart, width="stretch")

    st.dataframe(
        as_percent(scored, ["win_chance", "open_access", "sme_share", "deal_fit", "growth"])[
            ["topic", "your_score", "score", "awards_per_year", "win_chance", "open_access",
             "sme_share", "deal_fit", "growth", "in_top3_pct"]],
        hide_index=True, width="stretch",
        column_config={
            "topic": "Topic", "your_score": st.column_config.NumberColumn("Your score", format="%.2f"),
            "score": st.column_config.NumberColumn("Default score", format="%.2f"),
            "awards_per_year": st.column_config.NumberColumn("Tendered / year", format="%.0f"),
            "win_chance": pct("Win chance"), "open_access": pct("Openly tendered"), "sme_share": pct("SME share"),
            "deal_fit": pct("€250k–5M"), "growth": pct("Growth 2026"),
            "in_top3_pct": st.column_config.NumberColumn("Top 3 in random weightings", format="%.0f%%"),
        })

    trend = topic_years[topic_years["topic"].isin(topics["topic"])]
    pick = st.multiselect("Compare topics over time (2026 = January–November)",
                          sorted(trend["topic"].unique()),
                          default=["Cloud, hosting & operations", "Healthcare IT", "SAP & ERP"])
    st.altair_chart(alt.Chart(trend[trend["topic"].isin(pick)]).mark_line(point=True, strokeWidth=2).encode(
        x=alt.X("year:O", title=None), y=alt.Y("contracts:Q", title="Contracts"),
        color=alt.Color("topic:N", title=None), tooltip=["topic", "year", "contracts"],
    ).properties(height=260), width="stretch")

# ---------------------------------------------------------------- Buyers
with tab_buyers:
    st.markdown("Public buyers with enough history (at least 15 relevant contracts), scored within two groups: "
                "**key accounts** (≥ 15 tendered contracts per year) and **mid-size buyers**. "
                "The new-supplier rate is the share of 2025–26 contracts that went to a company the buyer had not used before.")
    f1, f2 = st.columns([1, 2])
    tier = f1.radio("Group", ["Key account", "Mid-size buyer"], horizontal=True)
    state_pick = f2.multiselect("Federal state", sorted(buyers["state"].dropna().unique()))
    view = buyers[buyers["tier"] == tier]
    if state_pick:
        view = view[view["state"].isin(state_pick)]
    st.dataframe(
        as_percent(view, ["new_supplier", "win_chance", "open_access", "deal_fit"]).sort_values("score", ascending=False)[
            ["rank_in_tier", "buyer", "state", "score", "awards_per_year", "new_supplier", "win_chance",
             "open_access", "deal_fit", "main_topics", "top_supplier"]],
        hide_index=True, width="stretch",
        column_config={
            "rank_in_tier": st.column_config.NumberColumn("Rank"),
            "score": st.column_config.ProgressColumn("Score", min_value=0, max_value=1, format="%.2f"),
            "awards_per_year": st.column_config.NumberColumn("Tendered / year", format="%.0f"),
            "buyer": st.column_config.TextColumn("Buyer", width="large"), "state": "State",
            "new_supplier": pct("New suppliers"), "win_chance": pct("Win chance"),
            "open_access": pct("Openly tendered"), "deal_fit": pct("€250k–5M"),
            "main_topics": "Main topics", "top_supplier": "Most frequent supplier (wins)",
        })

# ---------------------------------------------------------------- Bid list
with tab_bids:
    st.markdown(f"Tenders open on **{pd.Timestamp(snapshot):%d %B %Y}**, ranked by priority = 40% topic score + "
                "30% buyer score + 15% deal size fit + 15% time to prepare. Missing information counts as average.")
    bid = tenders[tenders["status"] == "Bid list"].copy()
    target_keys = set(buyers.loc[(buyers["tier"] == "Key account") | (buyers["rank_in_tier"] <= 15), "buyer_key"])
    bid["target_buyer"] = bid["buyer_key"].isin(target_keys)

    f1, f2, f3, f4 = st.columns([1, 2, 2, 1])
    min_days = f1.slider("Min. days left", 0, 30, 10)
    all_topics = sorted({t for ts in bid["topics"] for t in ts.split(", ") if t})
    topic_pick = f2.multiselect("Topics", all_topics)
    state_pick = f3.multiselect("Federal state ", sorted(bid["state"].dropna().unique()))
    only_targets = f4.checkbox("Target buyers only")

    view = bid[bid["days_left"] >= min_days]
    if topic_pick:
        view = view[view["topics"].apply(lambda ts: any(t in ts for t in topic_pick))]
    if state_pick:
        view = view[view["state"].isin(state_pick)]
    if only_targets:
        view = view[view["target_buyer"]]

    k1, k2, k3 = st.columns(3)
    k1.metric("Open tenders relevant for a consultancy", len(bid))
    k2.metric("Matching your filters", len(view))
    k3.metric("At target buyers", int(view["target_buyer"].sum()))

    st.dataframe(
        view.sort_values("priority", ascending=False)[
            ["priority", "title", "buyer_name", "state", "deadline", "days_left", "estimated_value_eur",
             "topics", "target_buyer", "url"]],
        hide_index=True, width="stretch", height=600,
        column_config={
            "priority": st.column_config.ProgressColumn("Priority", min_value=0, max_value=1, format="%.2f"),
            "title": st.column_config.TextColumn("Tender", width="large"),
            "buyer_name": "Buyer", "state": "State",
            "deadline": st.column_config.DateColumn("Deadline", format="DD.MM.YYYY"),
            "days_left": st.column_config.NumberColumn("Days left"),
            "estimated_value_eur": st.column_config.NumberColumn("Estimated value", format="€%.0f"),
            "topics": "Topics", "target_buyer": st.column_config.CheckboxColumn("Target buyer"),
            "url": st.column_config.LinkColumn("TED", display_text="open"),
        })
    st.download_button("Download this list (CSV)", view.to_csv(index=False).encode("utf-8"),
                       file_name=f"bid_list_{snapshot}.csv", mime="text/csv")
    st.caption("Weekly update: python src/download_open.py → python src/score_open.py → python src/export_dashboard.py")
