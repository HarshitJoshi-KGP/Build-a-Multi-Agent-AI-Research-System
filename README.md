# Multi-Agent AI Research System

[![tests](https://github.com/HarshitJoshi-KGP/Build-a-Multi-Agent-AI-Research-System/actions/workflows/tests.yml/badge.svg)](https://github.com/HarshitJoshi-KGP/Build-a-Multi-Agent-AI-Research-System/actions/workflows/tests.yml)
[![Live demo](https://img.shields.io/badge/demo-Streamlit-ff4b4b.svg)](https://p7sd7kwhpxkl3zxjay4ksd.streamlit.app/)

Turns a topic into a sourced research report, then reviews and revises its own draft.

```
Search agent -> Reader agent -> Writer -> Critic --score >= 8--> best draft
 (Tavily)      (BeautifulSoup)             ^  |
                                           |  score < 8, max 2 revisions
                                           +-- Reviser
```

| Stage | Model | What it does |
|---|---|---|
| Search agent | Gemini Flash-Lite | Calls Tavily: up to 8 news results from the last 30 days |
| Reader agent | Gemini Flash-Lite | Picks 2-3 URLs and scrapes them |
| Writer | Gemini Flash | Writes a report that lists its sources |
| Critic | Gemini Flash | Scores the report out of 10 with specific feedback |
| Reviser | Gemini Flash | Rewrites the report using the feedback and the original research |

The highest-scoring draft is kept, so a revision that scores worse is discarded.
If Gemini Flash is slow, busy or over its limit, the writer, critic and reviser switch to Flash-Lite.
If a stage fails, the app shows the error and never fills in placeholder content.

## Run

```
pip install -r requirements.txt
streamlit run app.py        # web app, with PDF and DOCX export
python pipeline.py          # command line
```

Create a `.env` file:

```
GOOGLE_API_KEY=...
TAVILY_API_KEY=...
```

To host it on Streamlit Community Cloud, set the main file to `app.py`. Add the two keys under Secrets.
Visitors then spend your API quota, so consider keeping the app private.

## Test

The tests replace the LLM and network calls with fakes, so no API keys are needed.

```
pip install -r requirements-dev.txt
python -m pytest
```

## Limitations

- The critic's score is an LLM's opinion, not a measure of factual accuracy.
- Search covers recent news only, so older background material can be missed.
- Pages that need JavaScript or block scrapers are skipped.
