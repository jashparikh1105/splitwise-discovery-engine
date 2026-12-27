"""Splitwise Discovery Engine: public demo.
Findings and opportunity scoring from 8,000+ labelled public posts, plus a live
"try the engine" tab that labels new feedback with the same Gemini prompt."""
import json, os, re
import numpy as np
import pandas as pd
import altair as alt
import streamlit as st

st.set_page_config(page_title="Splitwise Discovery Engine", page_icon="🔎", layout="wide")

# Okabe-Ito: colour-blind-safe
PALETTE = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00", "#999999"]
SOURCES = ["playstore", "appstore", "reddit", "youtube"]
SRC_LABEL = {"playstore": "Play Store", "appstore": "App Store", "reddit": "Reddit", "youtube": "YouTube"}
STAGES = ["S1_LOGGED", "S2_ACCEPTED", "S3_PAID", "S4_RECORDED", "NONE"]
STAGE_LABEL = {"S1_LOGGED": "S1 Logged", "S2_ACCEPTED": "S2 Accepted", "S3_PAID": "S3 Paid",
               "S4_RECORDED": "S4 Recorded", "NONE": "None (not about settling)"}
THEME_LABEL = {
    "T01_LIMIT_PAYWALL": "Daily limit / paywall", "T02_LATE_BATCH_LOGGING": "Late or batch logging",
    "T03_UNLOGGED_SPENDS": "Unlogged cash/small spends", "T04_COMPLEX_SPLIT": "Complex / unequal splits",
    "T05_BALANCE_CONFUSION": "Balance confusion", "T06_FAIRNESS_DISPUTE": "Fairness dispute",
    "T07_EDIT_ERRORS": "Wrong entries / edits", "T08_DELIBERATE_DEFERRAL": "\"Settle later\" deferral",
    "T09_SMALL_AMOUNT": "Too small to bother", "T10_ASKING_AWKWARD": "Awkward to ask",
    "T11_RECIPROCITY": "\"It evens out\"", "T12_FORGETTING": "Forgetting",
    "T13_CASH_CONSTRAINT": "Short of money", "T14_SETTLE_OUTSIDE_APP": "Settled outside the app",
    "T15_NOT_RECORDED": "Paid but not recorded", "T16_PARTIAL_PAYMENT": "Partial payments",
    "T17_TRACKER_BURDEN": "One person tracks everything", "T18_SWITCHED_ALTERNATIVE": "Switched to alternative",
    "T19_WORKING_SYSTEM": "A system that works", "T20_REMINDER_MENTION": "Mentions reminders",
    "T21_MEMBER_EXIT": "Member left with dues", "T22_APP_BUG_UI": "App bug / UI",
    "T23_PRAISE_GENERIC": "Generic praise"}

# Opportunity areas: themes grouped by lever, with fixability judged against the brief's constraints
# (no automated reminders to people who owe, no incentives, no change to payments/UPI).
AREAS = [
    ("Late or incomplete logging", ["T02_LATE_BATCH_LOGGING", "T03_UNLOGGED_SPENDS", "T04_COMPLEX_SPLIT"], "S1",
     "High", "Faster, more complete capture from messy input is a pure product lever."),
    ("Balance confusion & fairness disputes", ["T05_BALANCE_CONFUSION", "T06_FAIRNESS_DISPUTE", "T07_EDIT_ERRORS"], "S2",
     "High", "Explaining who owes what, and why, is within the product's control."),
    ("Paid outside the app, not recorded", ["T14_SETTLE_OUTSIDE_APP", "T15_NOT_RECORDED", "T16_PARTIAL_PAYMENT"], "S4",
     "High", "Making it effortless to record an outside payment needs no change to UPI."),
    ("Awkward to ask, forgetting, tracker burden", ["T10_ASKING_AWKWARD", "T12_FORGETTING", "T17_TRACKER_BURDEN", "T09_SMALL_AMOUNT"], "S3",
     "Medium", "Automated nudges are not allowed; the product can only support the person who is owed."),
    ("Deliberate deferral & 'it evens out' norms", ["T08_DELIBERATE_DEFERRAL", "T11_RECIPROCITY"], "S3",
     "Low", "Group norms; changing them would need nudges or incentives."),
    ("Member exits & long-open balances", ["T21_MEMBER_EXIT", "T13_CASH_CONSTRAINT"], "S3",
     "Low", "Driven by relationships and money situations outside the app."),
    ("Daily limit / paywall", ["T01_LIMIT_PAYWALL"], "S1",
     "Low", "A pricing decision with a revenue trade-off, not a growth-team product fix."),
]
FIX_WEIGHT = {"High": 1.0, "Medium": 0.5, "Low": 0.15}


@st.cache_data
def load_data():
    path = "labels_v2.csv" if os.path.exists("labels_v2.csv") else "labels_v1.csv"
    df = pd.read_csv(path, dtype={"id": str})
    df["src"] = df["source"].replace({"reddit_post": "reddit", "reddit_comment": "reddit"})
    df["relevant"] = df["relevant"].astype(str).str.lower().eq("true")
    df["themes_l"] = df["themes"].fillna("").apply(lambda s: [t for t in str(s).split("|") if t])
    df["stages_l"] = df["funnel_stage"].fillna("").apply(lambda s: [t for t in str(s).split("|") if t])
    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    df = df.drop(columns=[c for c in ["author_hash", "query_term"] if c in df.columns])
    return df, path


def share_by_source(rel, col, keys):
    """% of relevant items per source whose list column contains each key."""
    rows = []
    for s in SOURCES:
        d = rel[rel["src"] == s]
        n = len(d)
        for k in keys:
            rows.append({"src": s, "key": k, "pct": (d[col].apply(lambda l: k in l).mean() * 100) if n else np.nan, "n": n})
    return pd.DataFrame(rows)


df, DATA_PATH = load_data()

# ---------------- Sidebar ----------------
st.sidebar.header("Filters")
src_sel = st.sidebar.multiselect("Source", SOURCES, default=SOURCES, format_func=SRC_LABEL.get)
groups = sorted(df["group_type"].dropna().unique())
grp_sel = st.sidebar.multiselect("Group type", groups, default=groups)
yr_min, yr_max = int(df["year"].min()), int(df["year"].max())
yr = st.sidebar.slider("Year", yr_min, yr_max, (max(yr_min, 2018), yr_max))
rel_only = st.sidebar.checkbox("Relevant items only", value=True)
st.sidebar.caption(f"Data file: `{DATA_PATH}` · {len(df):,} labelled items")

f = df[df["src"].isin(src_sel) & df["group_type"].isin(grp_sel) & df["year"].between(*yr)]
if rel_only:
    f = f[f["relevant"]]

st.title("Why do shared expenses stay open?")
st.caption("An AI discovery engine on 8,000+ public posts about Splitwise and splitting money in India: "
           "Play Store, App Store, Reddit and YouTube, labelled against the 4 steps an expense must pass to be settled within 7 days.")

tab1, tab2, tab3, tab4 = st.tabs(["📊 Findings", "🎯 Opportunities", "🧪 Try the engine", "⚙️ How it works"])

# ================= TAB 1: FINDINGS =================
with tab1:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Items in view", f"{len(f):,}")
    c2.metric("Relevant (all data)", f"{df['relevant'].mean():.0%}")
    c3.metric("Sources", len(src_sel))
    c4.metric("With a known outcome", f"{(f['outcome'] != 'unknown').sum():,}")

    st.subheader("Where in the settlement journey do people struggle?")
    st.caption("% of relevant items in each source that touch each step (an item can touch more than one). "
               "Store reviews talk about logging; Reddit and YouTube, where people describe behaviour, talk about agreeing and paying.")
    sb = share_by_source(f, "stages_l", STAGES).dropna()
    sb["Source"] = sb["src"].map(SRC_LABEL)
    sb["Step"] = sb["key"].map(STAGE_LABEL)
    ch = alt.Chart(sb).mark_bar().encode(
        x=alt.X("Step:N", sort=[STAGE_LABEL[s] for s in STAGES], title=None),
        xOffset=alt.XOffset("Source:N", sort=[SRC_LABEL[s] for s in SOURCES]),
        y=alt.Y("pct:Q", title="% of relevant items"),
        color=alt.Color("Source:N", scale=alt.Scale(domain=[SRC_LABEL[s] for s in SOURCES], range=PALETTE[:4])),
        tooltip=["Source", "Step", alt.Tooltip("pct:Q", format=".1f"), "n"]).properties(height=320)
    st.altair_chart(ch, width="stretch")

    st.subheader("Theme ranking (equal-weighted across sources)")
    st.caption("Each source counts equally, so 5,000+ Play Store reviews don't drown out Reddit and YouTube.")
    themes = list(THEME_LABEL)
    tb = share_by_source(f, "themes_l", themes).pivot(index="key", columns="src", values="pct")
    tb = tb.reindex(columns=[s for s in SOURCES if s in tb.columns])
    tb["Equal-weighted %"] = tb.mean(axis=1, skipna=True)
    tb["Items"] = [f["themes_l"].apply(lambda l, k=k: k in l).sum() for k in tb.index]
    tb.index = [THEME_LABEL[k] for k in tb.index]
    tb = tb.rename(columns=SRC_LABEL).sort_values("Equal-weighted %", ascending=False)
    st.dataframe(tb.style.format("{:.1f}", subset=[c for c in tb.columns if c != "Items"]).background_gradient(
        cmap="Blues", subset=["Equal-weighted %"]), width="stretch", height=420)

    cl, cr = st.columns(2)
    with cl:
        st.subheader("Paywall complaints are fading")
        store = df[df["src"].isin(["playstore", "appstore"]) & df["relevant"]]
        tr = store.groupby("year").agg(n=("id", "size"), pct=("themes_l", lambda s: s.apply(lambda l: "T01_LIMIT_PAYWALL" in l).mean() * 100))
        tr = tr[tr["n"] >= 30].reset_index()
        st.altair_chart(alt.Chart(tr).mark_line(point=True, color=PALETTE[5]).encode(
            x=alt.X("year:O", title="Year"), y=alt.Y("pct:Q", title="% of relevant store reviews"),
            tooltip=["year", alt.Tooltip("pct:Q", format=".1f"), "n"]).properties(height=280), width="stretch")
        st.caption("Share of relevant store reviews mentioning the daily limit or Pro paywall (years with 30+ reviews).")
    with cr:
        st.subheader("Each group struggles differently")
        g = f[f["group_type"] != "unknown"].explode("themes_l").dropna(subset=["themes_l"])
        gsize = f[f["group_type"] != "unknown"].groupby("group_type").size()
        if len(g):
            hm = g.groupby(["group_type", "themes_l"]).size().div(gsize, level="group_type").mul(100).rename("pct").reset_index()
            top = hm.groupby("themes_l")["pct"].max().sort_values(ascending=False).head(12).index
            hm = hm[hm["themes_l"].isin(top)]
            hm["Theme"] = hm["themes_l"].map(THEME_LABEL)
            st.altair_chart(alt.Chart(hm).mark_rect().encode(
                x=alt.X("group_type:N", title=None), y=alt.Y("Theme:N", title=None),
                color=alt.Color("pct:Q", scale=alt.Scale(scheme="blues"), title="%"),
                tooltip=["group_type", "Theme", alt.Tooltip("pct:Q", format=".0f")]).properties(height=280), width="stretch")
            st.caption("% of items in each group type (where stated) carrying each theme.")

    st.subheader("Evidence explorer")
    pick = st.selectbox("Theme", list(THEME_LABEL), format_func=THEME_LABEL.get, index=list(THEME_LABEL).index("T10_ASKING_AWKWARD"))
    ev = f[f["themes_l"].apply(lambda l: pick in l)]
    st.caption(f"{len(ev):,} items in view. Every label carries a word-for-word supporting quote from the source text.")
    show = ev[["source", "rating", "group_type", "evidence_quote", "unmet_need", "confidence"]].head(200)
    st.dataframe(show, width="stretch", height=300)
    for _, r in ev.head(5).iterrows():
        with st.expander(f"{SRC_LABEL.get(r['src'], r['src'])} · {str(r['evidence_quote'])[:90]}"):
            st.write(r["text"])

# ================= TAB 2: OPPORTUNITIES =================
with tab2:
    st.subheader("Which opportunity areas could move the 7-day settlement rate?")
    st.caption("Themes grouped into areas by the lever that would address them. Computed on all relevant items, regardless of the sidebar filters.")
    rel = df[df["relevant"]]
    rows = []
    for name, codes, stage, fix, why in AREAS:
        has = rel["themes_l"].apply(lambda l, c=codes: any(t in l for t in c))
        per = {s: has[rel["src"] == s].mean() * 100 for s in SOURCES}
        eq = float(np.nanmean(list(per.values())))
        known = rel[has & (rel["outcome"] != "unknown")]
        sev = (known["outcome"].isin(["settled_delayed", "unsettled_or_written_off"]).mean() * 100) if len(known) else np.nan
        rows.append({"Opportunity area": name, "Step": stage, "Frequency (equal-weighted %)": eq,
                     "Sources ≥2%": sum(v >= 2 for v in per.values()),
                     "Severity (% delayed or unsettled)": sev, "Outcome n": len(known),
                     "Fixable within constraints": fix, "Why": why,
                     "Score": eq * FIX_WEIGHT[fix]})
    opp = pd.DataFrame(rows).sort_values("Score", ascending=False).reset_index(drop=True)
    opp.index = opp.index + 1
    st.dataframe(opp.style.format({"Frequency (equal-weighted %)": "{:.1f}", "Severity (% delayed or unsettled)": "{:.0f}", "Score": "{:.1f}"}),
                 width="stretch")
    st.caption("Score = equal-weighted frequency × fixability weight (High 1.0, Medium 0.5, Low 0.15). "
               "Severity is shown for context only: few posts state an outcome, so its sample is small.")
    sc = alt.Chart(opp).mark_circle(opacity=0.85).encode(
        x=alt.X("Frequency (equal-weighted %):Q"),
        y=alt.Y("Fixable within constraints:N", sort=["High", "Medium", "Low"]),
        size=alt.Size("Outcome n:Q", legend=None, scale=alt.Scale(range=[150, 1500])),
        color=alt.Color("Step:N", scale=alt.Scale(range=PALETTE)),
        tooltip=list(opp.columns[:7])).properties(height=300)
    labels = sc.mark_text(align="left", dx=14, fontSize=12).encode(text="Opportunity area:N", size=alt.value(12))
    st.altair_chart(sc + labels, width="stretch")
    st.info("**Reading this:** the loudest public theme (the paywall) is not the best opportunity: it's a pricing decision. "
            "The high-fixability areas are logging, balance clarity/fairness and recording outside payments. "
            "'Paid but not recorded' is almost silent in public posts because people don't write reviews about forgetting to tap a button, "
            "so the survey and interviews test it directly.")

# ================= TAB 3: TRY THE ENGINE =================
def load_spec(path="labeling_spec.md"):
    s = open(path, encoding="utf-8").read()
    a, b = s.index("## SECTION A"), s.index("## SECTION B")
    prompt = s[a:b].split("\n", 1)[1].replace("---", "").strip()
    schema = json.loads(re.search(r"```json\s*(\{.*?\})\s*```", s[b:], re.S).group(1))
    return prompt, schema


def has_key():
    try:
        return "GEMINI_API_KEY" in st.secrets
    except Exception:
        return False


EXAMPLES = ("Only 3 expenses a day on the free plan?? Useless on a Goa trip, moving to GPay split.\n"
            "bhai baad mein de dunga, trip ke baad sab ek saath settle karte hain\n"
            "Nice video bro, your editing is fire")

with tab3:
    st.subheader("Label new feedback with the same prompt the engine used")
    st.caption("Paste 1–10 pieces of feedback, one per line. The engine returns structured labels and checks that each supporting quote really appears in the text.")
    if st.button("Fill in examples"):
        st.session_state["inp"] = EXAMPLES
    txt = st.text_area("Feedback (one per line)", key="inp", height=160)
    st.session_state.setdefault("runs", 0)
    if st.button("Label it", type="primary"):
        lines = [l.strip()[:2000] for l in txt.splitlines() if l.strip()][:10]
        if not lines:
            st.warning("Paste at least one line.")
        elif st.session_state["runs"] >= 5:
            st.warning("Demo limit reached for this session (5 runs). Refresh later to try again.")
        elif not has_key():
            st.error("The app owner hasn't added a Gemini API key yet.")
        else:
            st.session_state["runs"] += 1
            from google import genai
            from google.genai import types
            prompt, schema = load_spec()
            client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
            items = [{"id": f"demo_{i+1}", "text": t} for i, t in enumerate(lines)]
            msg = (f'Label the following {len(items)} items. Return {{"results":[...]}} with one object per item, same ids, same order.\n\n'
                   + "\n\n".join(f"[id={x['id']} | source=user_input]\n{x['text']}" for x in items))
            cfg = types.GenerateContentConfig(system_instruction=prompt, temperature=0,
                                              response_mime_type="application/json", response_schema=schema)
            model = st.secrets.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
            try:
                with st.spinner("Labelling…"):
                    try:
                        resp = client.models.generate_content(model=model, contents=msg, config=cfg)
                    except Exception as e:
                        if "not found" in str(e).lower() or "404" in str(e):
                            lite = sorted(m.name for m in client.models.list() if "flash-lite" in m.name)
                            resp = client.models.generate_content(model=lite[-1], contents=msg, config=cfg)
                        else:
                            raise
                res = json.loads(resp.text)["results"]
                norm = lambda s: re.sub(r"\s+", " ", str(s)).strip().lower()
                out = []
                for x, it in zip(res, items):
                    q = x.get("evidence_quote", "")
                    out.append({"Feedback": it["text"][:120], "Relevant": x.get("relevant"),
                                "Step": " | ".join(x.get("funnel_stage", [])),
                                "Themes": " | ".join(THEME_LABEL.get(t, t) for t in x.get("themes", [])),
                                "Group": x.get("group_type"), "Unmet need": x.get("unmet_need"),
                                "Quote check": "✅ found in text" if (not q or norm(q) in norm(it["text"])) else "❌ not in text",
                                "Confidence": x.get("confidence")})
                st.dataframe(pd.DataFrame(out), width="stretch")
                with st.expander("Raw structured output (JSON)"):
                    st.json(res)
            except Exception as e:
                if "429" in str(e) or "RESOURCE" in str(e):
                    st.error("The free API quota is used up for now. Please try again in a few minutes.")
                else:
                    st.error(f"Something went wrong: {str(e)[:200]}")

# ================= TAB 4: HOW IT WORKS =================
with tab4:
    st.markdown(open("how_it_works.md", encoding="utf-8").read())
