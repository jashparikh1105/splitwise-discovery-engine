# Splitwise Discovery Engine

A public demo of an AI discovery engine that labelled 8,000+ public posts (Play Store, App Store, Reddit, YouTube) about splitting and settling shared expenses in India, against the 4 steps an expense must pass to be settled within 7 days.

**Tabs:** Findings · Opportunities · Try the engine (live Gemini labelling) · How it works

**Files**
- `app.py`: the Streamlit app
- `labels_v1.csv` / `labels_v2.csv`: labelled dataset (the app uses v2 if present)
- `labeling_spec.md`: the system prompt + JSON schema used for labelling (v2)
- `how_it_works.md`: methodology text shown in the app
- `requirements.txt`

Run locally: `pip install -r requirements.txt && streamlit run app.py`
The "Try the engine" tab needs a `GEMINI_API_KEY` in Streamlit secrets.
