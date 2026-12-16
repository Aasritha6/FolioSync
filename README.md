# FolioSync

Upload your Zerodha / Groww holdings CSV or your CAMS / KFintech CAS statement and see
where your money actually sits: weight and P&L per holding, how concentrated the
portfolio is, exposure per fund house, and which of today's market headlines touch
the things you own.

Live demo: https://foliosync-production.up.railway.app

## What it does

**Parsing (`foliosync/parsers.py`).** CSVs from different brokers name their columns
differently (`Qty.` vs `Quantity`, `Cur. val` vs `Current Value`), so columns are matched
against a list of aliases and values are cleaned of `₹` and commas. CAS PDFs go through
[casparser](https://github.com/codereverser/casparser); password-protected ones ask for
the PAN. If casparser can't read a file, a regex pass over the extracted text picks up
`Fund: … Units … NAV … Current Value … Invested` lines. Every parser returns the same
`Portfolio` object, so nothing downstream cares where the data came from.

**Analytics (`foliosync/analytics.py`).** Totals and P&L, weights, top-1 and top-5 share,
the Herfindahl-Hirschman index (sum of squared weights; under 1,500 is usually called
diversified, over 2,500 concentrated) and *effective number of holdings* (10,000 / HHI).
Mutual funds are also grouped by AMC, since five funds from one fund house are still one
company's risk.

**News impact (`foliosync/insights.py`).** Today's headlines (Anakin Wire) and the largest
holdings with their weights go to Llama 3.3 on Groq, which must answer in a fixed JSON
schema: for each relevant headline, which holding, which direction, and why. The response
is then checked: alerts naming a holding you don't own, or a headline number that wasn't
in the list, are dropped, so the model can't invent news or holdings. It's told to describe
exposure, not to predict prices or give buy/sell calls.

**Market tab.** Nifty breadth, new 52-week highs and IPOs from Anakin Wire. Calls are
polled with a timeout and cached for five minutes; if a feed is down the tab says so
instead of showing placeholder data.

## Run

```bash
pip install -r requirements.txt
cp .env.example .env              # GROQ_API_KEY, ANAKIN_API_KEY (only needed for news and market tabs)
streamlit run app.py              # click "Use sample portfolio" to try it without your own file
pytest -q                         # 10 tests: CSV/CAS parsing, analytics, LLM output checks
```

There's also a REST API over the same code: `uvicorn foliosync.api:app --port 8000`
(`POST /api/portfolio`, `POST /api/news-impact`, `GET /api/market/{ipos|breadth|52w-highs|forex}`).

Docker: `docker compose up --build`, then open http://localhost:8501.

## Privacy

Uploaded files are parsed in memory and never written to disk except as a temporary file
for casparser, which is deleted straight after. Only holding names and weights are sent to
the LLM, not quantities, PAN or folio numbers.

## Layout

```
app.py                 Streamlit UI
foliosync/
  parsers.py           CSV + CAS -> Portfolio
  analytics.py         totals, weights, HHI, AMC exposure, movers
  insights.py          headline -> holding impact via Groq, with output checks
  market.py            Anakin Wire client (poll, timeout, cache)
  api.py               FastAPI
samples/               sample Zerodha export
tests/
```
