### What this engine is for
Splitwise's goal is to **increase the % of shared expenses fully settled within 7 days of being added**. An expense settles only if it passes 4 steps: **S1 Logged → S2 Accepted → S3 Paid → S4 Recorded**. The engine labels public feedback against those steps, so every insight points to a lever on the metric, not just a sentiment score.

### Sources & volume (collected 22 Dec 2026)
| Source | Items | Method |
|---|---|---|
| Google Play reviews (India, English) | 5,979 | `google-play-scraper`, newest + most relevant, de-duplicated |
| App Store reviews (India) | 485 | Apple's public review RSS feed |
| YouTube comments (32 trip/flatmate/money videos) | 1,892 | YouTube Data API v3 |
| Reddit posts + comments (15 Indian subreddits) | 80 | AI agent reading public, logged-out threads (Reddit API unavailable) |
| **Total** | **8,436** (8,158 after removing very short texts) | |

Only public pages were used; usernames were dropped.

### Pipeline
1. **Collect** from 4 public sources into one common format.
2. **Clean:** short texts, duplicates, other scripts and usernames removed.
3. **Label** with Gemini (temperature 0, batches of 20) against a fixed spec: relevance, funnel step, 23 theme codes, group type, outcome, settle channel, speaker role, amount band, unmet need, a **word-for-word supporting quote** and a confidence score. Output must follow a fixed structure.
4. **Check automatically:** every quote must appear in the source text; a 5% sample is labelled twice.
5. **Check against a human:** 20 items labelled by hand, without seeing the AI labels first.
6. **Score opportunities:** themes grouped by lever; each source weighted equally; ranked by frequency × whether the lever is allowed under the project's constraints.

### Handling complaint bias
Public posts over-represent unhappy users, and quick settlements leave no trace. The engine therefore (a) reports **shares within each source**, not raw counts; (b) **weights sources equally**; (c) has an explicit code for **"a system that works"**; and (d) is paired with a survey that asks about each respondent's *most recent* expense, settled or not, to get a real base rate.

### Quality checks (v1 run, 8,158 items)
| Check | Result |
|---|---|
| Supporting quote found word for word in the text | 99.6% (32 failures) |
| Batches needing a retry / rows failing the output format | 1.7% / 0% |
| Same label when re-labelled (5% sample) | [pending] |
| Low confidence (< 0.5) | 0.6% |

### Golden set: human vs AI (20 items)
| Field | Round 1 | After human review |
|---|---|---|
| Relevant | 85% | 95% |
| Main funnel step | 35% | 75% |
| Main theme | 60% | 81% |
| Any theme overlap | 80% | 88% |
| Group type | 45% | 95% |

Round 1 exposed unclear step definitions (the human placed paywall complaints under S4), and the review exposed a real model error: **feature praise mislabelled as "a system that works"**. The spec was tightened to **v2** and those items were re-labelled.

### Limitations
Public posts rarely state outcomes, so severity is based on a small sample. Reddit is a targeted sample, not a random one. "Paid but not recorded" is under-reported publicly by nature, so it is tested in the survey and interviews instead.
