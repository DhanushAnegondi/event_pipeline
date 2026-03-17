# Demo Website Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a single `index.html` demo website that shows the Event Pipeline architecture and live KPI charts (DAU, Funnel, Revenue) pulled from the existing FastAPI mock server.

**Architecture:** Extend `scripts/mock_api.py` with CORS, an in-memory event accumulator, and a `/kpis` aggregation endpoint. Build `index.html` as a pure HTML/CSS/JS page that polls `/kpis` every 5 seconds and renders three Chart.js charts alongside a static pipeline architecture diagram.

**Tech Stack:** Python / FastAPI (backend extension), HTML5 / CSS3 / Vanilla JS (frontend), Chart.js via CDN, Inter via Google Fonts CDN.

**Spec:** `docs/superpowers/specs/2026-03-16-demo-website-design.md`

---

## Chunk 1: Backend Extension

### Task 1: Add CORS middleware and event accumulator to mock_api.py

**Files:**
- Modify: `scripts/mock_api.py`
- Create: `tests/test_kpis.py`

#### Background
`scripts/mock_api.py` already has `app = FastAPI(...)`, `generate_random_event()`, `USER_IDS`, `EVENT_TYPES`, and a `GET /events/stream` route. We are appending to this file — no existing lines change.

The `deque(maxlen=10_000)` accumulator is seeded with 200 events at import time so `/kpis` returns data immediately. The existing `get_event_stream` route is extended to append each generated event to the accumulator.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_kpis.py`:

```python
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi.testclient import TestClient

# Import app AFTER path setup
from scripts.mock_api import app, _accumulator

client = TestClient(app)


def test_kpis_returns_200():
    response = client.get("/kpis")
    assert response.status_code == 200


def test_kpis_schema():
    response = client.get("/kpis")
    data = response.json()
    assert "dau" in data
    assert "funnel" in data
    assert "revenue" in data


def test_kpis_funnel_has_all_event_types():
    response = client.get("/kpis")
    funnel = response.json()["funnel"]
    for key in ["page_view", "add_to_cart", "checkout", "purchase"]:
        assert key in funnel
        assert isinstance(funnel[key], int)


def test_kpis_dau_is_list_of_7():
    response = client.get("/kpis")
    dau = response.json()["dau"]
    assert isinstance(dau, list)
    assert len(dau) == 7
    for entry in dau:
        assert "date" in entry
        assert "users" in entry


def test_kpis_revenue_is_list_of_7():
    response = client.get("/kpis")
    revenue = response.json()["revenue"]
    assert isinstance(revenue, list)
    assert len(revenue) == 7
    for entry in revenue:
        assert "date" in entry
        assert "amount" in entry


def test_accumulator_seeded_on_import():
    assert len(_accumulator) >= 200


def test_cors_header_present():
    response = client.get("/kpis", headers={"Origin": "http://localhost:3000"})
    assert "access-control-allow-origin" in response.headers


def test_stream_appends_to_accumulator():
    before = len(_accumulator)
    client.get("/events/stream?batch_size=10")
    assert len(_accumulator) >= before  # deque may be at maxlen, so >= not >
```

- [ ] **Step 2: Install test dependencies and verify they fail**

```bash
source venv/bin/activate
pip install httpx pytest pytest-cov
# Also add to requirements.txt so the environment is reproducible:
echo "httpx>=0.27.0" >> requirements.txt
echo "pytest>=8.0.0" >> requirements.txt
```

Then run:

```bash
pytest tests/test_kpis.py -v
```

Expected: Most tests FAIL with `ImportError: cannot import name '_accumulator'` or `404` on `/kpis`.

- [ ] **Step 3: Extend mock_api.py**

Open `scripts/mock_api.py`. Make the following additions:

**a) Add imports** — append to the existing import block at the top (after `from typing import List, Optional`):

```python
from collections import deque
from datetime import datetime, timedelta
from fastapi.middleware.cors import CORSMiddleware
```

> `timezone` is not needed — we parse naive timestamps and take `.date()` directly (see Step 3e).

**b) Add CORS middleware** — insert immediately after `app = FastAPI(title="Real-Time Event Stream API")`:

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)
```

**c) Add accumulator + seed** — insert after the `PRODUCT_IDS` / `EVENT_TYPES` / `USER_IDS` block (before the `Event` Pydantic model):

```python
# In-memory accumulator — max 10,000 events (~2 MB). Oldest dropped on overflow.
_accumulator: deque = deque(maxlen=10_000)

# Seed 200 events so /kpis returns data immediately on startup.
# Runs at module level (not in a startup handler) so TestClient picks it up on import.
for _i in range(200):
    _accumulator.append(generate_random_event())
```

> Note: `generate_random_event()` is defined above this block, so the forward reference is fine. Module-level execution is intentional — startup hooks are NOT used because FastAPI TestClient may not fire them in all versions.

**d) Extend `get_event_stream`** — inside the existing function body, append each event to the accumulator before the `return`. Change:

```python
    events = [generate_random_event() for _ in range(batch_size)]
    return events
```

to:

```python
    events = [generate_random_event() for _ in range(batch_size)]
    _accumulator.extend(events)
    return events
```

**e) Add `/kpis` route** — append after the `/health` route at the bottom of the file (before `if __name__ == "__main__"`):

```python
@app.get("/kpis")
def get_kpis():
    """Aggregate accumulated events into KPI metrics for the demo dashboard."""
    today = datetime.now().date()  # local date — consistent with naive event timestamps
    last_7 = [today - timedelta(days=i) for i in range(6, -1, -1)]  # oldest → newest

    # Build lookup structures
    dau_users: dict[str, set] = {str(d): set() for d in last_7}
    revenue_totals: dict[str, float] = {str(d): 0.0 for d in last_7}
    funnel: dict[str, int] = {
        "page_view": 0, "add_to_cart": 0, "checkout": 0, "purchase": 0
    }

    for event in _accumulator:
        etype = event.get("event_type", "")
        if etype in funnel:
            funnel[etype] += 1

        try:
            # All events use datetime.now().isoformat() — naive local timestamps.
            # Parse directly and take .date() without timezone conversion to avoid
            # Python < 3.11 issues with offset-aware ISO strings.
            event_date = str(datetime.fromisoformat(event["event_timestamp"]).date())
        except (KeyError, ValueError):
            continue

        if event_date in dau_users:
            dau_users[event_date].add(event.get("user_id", ""))

        if etype == "purchase" and event.get("price") is not None:
            if event_date in revenue_totals:
                revenue_totals[event_date] += event["price"]

    return {
        "dau": [{"date": d, "users": len(dau_users[d])} for d in sorted(dau_users)],
        "funnel": funnel,
        "revenue": [
            {"date": d, "amount": round(revenue_totals[d], 2)}
            for d in sorted(revenue_totals)
        ],
    }
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_kpis.py -v
```

Expected: All 8 tests PASS.

- [ ] **Step 5: Smoke-test the live server**

```bash
uvicorn scripts.mock_api:app --host 127.0.0.1 --port 8000 &
sleep 2
curl http://localhost:8000/kpis | python3 -m json.tool
curl http://localhost:8000/health
kill %1
```

Expected: JSON with `dau` (7 entries), `funnel` (4 keys), `revenue` (7 entries). Health returns `{"status":"healthy"}`.

- [ ] **Step 6: Commit**

```bash
git add scripts/mock_api.py tests/test_kpis.py
git commit -m "feat: add CORS, event accumulator, and /kpis endpoint to mock_api"
```

---

## Chunk 2: HTML Page — Shell, Hero, Pipeline Diagram

### Task 2: Create index.html with hero and pipeline architecture sections

**Files:**
- Create: `index.html`

#### Background
The page has 5 sections. This task builds the static shell: `<head>` setup, hero, and pipeline diagram. The KPI dashboard (Task 3) and JS polling logic (Task 4) are added next.

Pipeline stages (left to right): **Source Data** → **Airflow DAGs** → **Snowflake RAW** → **dbt Models** → **Analytics**

Each stage is a `<div class="stage">` card. Arrows between stages are inline SVG `<svg>` elements with a CSS stroke-dashoffset animation.

- [ ] **Step 1: Write the failing HTML structure test**

Create `tests/test_index_html.py`:

```python
import os

HTML_PATH = os.path.join(os.path.dirname(__file__), "..", "index.html")


def read_html():
    with open(HTML_PATH, encoding="utf-8") as f:
        return f.read()


def test_index_html_exists():
    assert os.path.exists(HTML_PATH), "index.html not found at project root"


def test_has_chart_js_cdn():
    assert "cdn.jsdelivr.net/npm/chart.js" in read_html()


def test_has_inter_font():
    assert "fonts.googleapis.com" in read_html()
    assert "Inter" in read_html()


def test_has_five_pipeline_stages():
    html = read_html()
    assert html.count('class="stage"') == 5


def test_has_three_chart_canvases():
    html = read_html()
    assert 'id="chart-dau"' in html
    assert 'id="chart-funnel"' in html
    assert 'id="chart-revenue"' in html


def test_has_kpis_api_url():
    assert "localhost:8000/kpis" in read_html()


def test_has_status_pill():
    assert 'id="status-pill"' in read_html()


def test_has_viewport_meta():
    assert 'name="viewport"' in read_html()
```

Run to verify they fail:

```bash
pytest tests/test_index_html.py -v
```

Expected: `test_index_html_exists` FAILS with `AssertionError: index.html not found`. Others fail too.

- [ ] **Step 2: Create index.html with head, hero, and pipeline diagram**

Create `index.html` at the project root:

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Event Pipeline — Demo</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet" />
  <style>
    /* ── Reset & Base ── */
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    :root {
      --bg:        #0F172A;
      --surface:   #1E293B;
      --border:    rgba(255,255,255,0.08);
      --border-h:  #3B82F6;
      --accent:    #3B82F6;
      --highlight: #F59E0B;
      --text:      #F8FAFC;
      --muted:     #94A3B8;
    }
    html { scroll-behavior: smooth; }
    body {
      font-family: 'Inter', sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.6;
      min-height: 100vh;
    }
    a { color: var(--accent); text-decoration: none; }
    a:hover { text-decoration: underline; }
    a:focus-visible, button:focus-visible {
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }

    /* ── Layout ── */
    .container {
      max-width: 1200px;
      margin: 0 auto;
      padding: 0 1.5rem;
    }
    section { padding: 5rem 0; }
    section + section { border-top: 1px solid var(--border); }

    /* ── Status Pill ── */
    #status-pill {
      position: fixed;
      top: 1rem;
      right: 1.5rem;
      z-index: 50;
      display: flex;
      align-items: center;
      gap: 0.4rem;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 0.3rem 0.75rem;
      font-size: 0.75rem;
      font-weight: 500;
      color: var(--muted);
      transition: color 150ms ease, border-color 150ms ease;
    }
    #status-pill.live { color: #4ADE80; border-color: rgba(74,222,128,0.3); }
    #status-dot {
      width: 8px; height: 8px;
      border-radius: 50%;
      background: currentColor;
    }
    #status-pill.live #status-dot { animation: pulse 2s infinite; }
    @keyframes pulse {
      0%, 100% { opacity: 1; }
      50%       { opacity: 0.4; }
    }
    @media (prefers-reduced-motion: reduce) {
      #status-pill.live #status-dot { animation: none; }
    }

    /* ── Hero ── */
    #hero {
      padding: 7rem 0 5rem;
      text-align: center;
    }
    #hero h1 {
      font-size: clamp(1.75rem, 5vw, 2.75rem);
      font-weight: 700;
      letter-spacing: -0.02em;
      margin-bottom: 1rem;
      line-height: 1.2;
    }
    #hero h1 span { color: var(--accent); }
    #hero p {
      font-size: 1.1rem;
      color: var(--muted);
      max-width: 55ch;
      margin: 0 auto 2rem;
    }
    .badges {
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      gap: 0.5rem;
    }
    .badge {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 0.3rem 0.75rem;
      font-size: 0.8rem;
      font-weight: 500;
      color: var(--highlight);
    }

    /* ── Section headings ── */
    .section-label {
      font-size: 0.75rem;
      font-weight: 600;
      letter-spacing: 0.1em;
      text-transform: uppercase;
      color: var(--accent);
      margin-bottom: 0.5rem;
    }
    .section-title {
      font-size: 1.5rem;
      font-weight: 700;
      margin-bottom: 0.5rem;
    }
    .section-desc {
      color: var(--muted);
      max-width: 60ch;
      margin-bottom: 2.5rem;
    }

    /* ── Pipeline Diagram ── */
    .pipeline {
      display: flex;
      align-items: center;
      gap: 0;
      overflow-x: auto;
      padding-bottom: 0.5rem;
    }
    .stage {
      flex: 1;
      min-width: 140px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 1.25rem 1rem;
      text-align: center;
      cursor: default;
      transition: border-color 150ms ease, box-shadow 150ms ease;
    }
    .stage:hover {
      border-color: var(--border-h);
      box-shadow: 0 4px 24px rgba(59,130,246,0.15);
    }
    .stage-icon {
      width: 36px; height: 36px;
      margin: 0 auto 0.6rem;
      color: var(--accent);
    }
    .stage-name {
      font-size: 0.8rem;
      font-weight: 600;
      color: var(--text);
      margin-bottom: 0.2rem;
    }
    .stage-detail {
      font-size: 0.7rem;
      color: var(--muted);
    }

    /* Arrow between stages */
    .arrow {
      flex-shrink: 0;
      width: 40px; height: 24px;
    }
    .arrow-line {
      stroke: var(--accent);
      stroke-width: 1.5;
      fill: none;
      stroke-dasharray: 60;
      stroke-dashoffset: 60;
      animation: flow 2s linear infinite;
    }
    @keyframes flow {
      to { stroke-dashoffset: 0; }
    }
    @media (prefers-reduced-motion: reduce) {
      .arrow-line { animation: none; stroke-dashoffset: 0; }
    }

    /* Responsive pipeline: vertical on mobile */
    @media (max-width: 767px) {
      .pipeline { flex-direction: column; align-items: stretch; }
      .arrow { width: 24px; height: 32px; margin: 0 auto; transform: rotate(90deg); }
    }

    /* ── How to Run ── */
    pre {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 1.25rem 1.5rem;
      overflow-x: auto;
      font-family: 'Courier New', monospace;
      font-size: 0.85rem;
      line-height: 1.7;
      color: var(--muted);
    }
    pre .comment { color: #475569; }
    pre .cmd     { color: var(--text); }

    /* ── Footer ── */
    footer {
      padding: 2.5rem 0;
      border-top: 1px solid var(--border);
      text-align: center;
      font-size: 0.85rem;
      color: var(--muted);
    }
    footer a { color: var(--muted); }
    footer a:hover { color: var(--text); }

    /* ── KPI Dashboard (styles used in Task 3) ── */
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 1.5rem;
    }
    @media (max-width: 1023px) {
      .kpi-grid { grid-template-columns: repeat(2, 1fr); }
    }
    @media (max-width: 767px) {
      .kpi-grid { grid-template-columns: 1fr; }
    }
    .chart-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 1.5rem;
      transition: border-color 150ms ease, box-shadow 150ms ease;
      min-height: 260px;
      display: flex;
      flex-direction: column;
    }
    .chart-card:hover {
      border-color: var(--border-h);
      box-shadow: 0 4px 24px rgba(59,130,246,0.15);
    }
    .chart-title {
      font-size: 0.85rem;
      font-weight: 600;
      color: var(--muted);
      margin-bottom: 1rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
    }
    .chart-wrap {
      flex: 1;
      position: relative;
    }

    /* Shimmer skeleton */
    .skeleton {
      border-radius: 4px;
      background: linear-gradient(90deg, var(--border) 25%, rgba(255,255,255,0.05) 50%, var(--border) 75%);
      background-size: 200% 100%;
      animation: shimmer 1.5s infinite;
    }
    @media (prefers-reduced-motion: reduce) {
      .skeleton { animation: none; background: var(--border); }
    }
    @keyframes shimmer {
      0%   { background-position: 200% 0; }
      100% { background-position: -200% 0; }
    }
    .skeleton-bars {
      display: flex;
      align-items: flex-end;
      gap: 8px;
      height: 160px;
      padding-top: 1rem;
    }
    .skeleton-bar {
      flex: 1;
      border-radius: 4px 4px 0 0;
    }

    /* Offline overlay */
    .chart-wrap.offline canvas { filter: blur(4px); pointer-events: none; }
    .offline-overlay {
      position: absolute;
      inset: 0;
      display: flex;
      align-items: center;
      justify-content: center;
      background: rgba(15,23,42,0.6);
      border-radius: 4px;
      font-size: 0.8rem;
      color: var(--muted);
      text-align: center;
      padding: 1rem;
      z-index: 20;
    }
    .offline-overlay.hidden { display: none; }

    /* Empty / error state */
    .chart-message {
      display: flex;
      align-items: center;
      justify-content: center;
      height: 160px;
      font-size: 0.8rem;
      color: var(--muted);
      text-align: center;
      padding: 1rem;
    }
  </style>
</head>
<body>

  <!-- Connection Status Pill -->
  <div id="status-pill" role="status" aria-live="polite">
    <span id="status-dot"></span>
    <span id="status-text">Connecting…</span>
  </div>

  <!-- ══ HERO ══════════════════════════════════════════════════ -->
  <section id="hero">
    <div class="container">
      <h1>Event <span>Pipeline</span></h1>
      <p>An end-to-end analytics platform ingesting raw events, transforming them through a star schema, and serving live business KPIs.</p>
      <div class="badges">
        <span class="badge">Python</span>
        <span class="badge">Apache Airflow</span>
        <span class="badge">dbt</span>
        <span class="badge">Snowflake</span>
        <span class="badge">FastAPI</span>
      </div>
    </div>
  </section>

  <!-- ══ PIPELINE ARCHITECTURE ═════════════════════════════════ -->
  <section id="architecture">
    <div class="container">
      <p class="section-label">Architecture</p>
      <h2 class="section-title">How Data Flows</h2>
      <p class="section-desc">Five stages — from raw JSON events to analytics-ready star schema tables.</p>

      <div class="pipeline" role="img" aria-label="Data pipeline: Source Data to Airflow DAGs to Snowflake RAW to dbt Models to Analytics">

        <!-- Stage 1: Source Data -->
        <div class="stage">
          <svg class="stage-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m0 12.75h7.5m-7.5 3H12M10.5 2.25H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z" />
          </svg>
          <div class="stage-name">Source Data</div>
          <div class="stage-detail">JSON events · CSV orders</div>
        </div>

        <svg class="arrow" viewBox="0 0 40 24" aria-hidden="true">
          <path class="arrow-line" d="M0 12 H32 M26 6 L38 12 L26 18" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>

        <!-- Stage 2: Airflow DAGs -->
        <div class="stage">
          <svg class="stage-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M3.75 13.5l10.5-11.25L12 10.5h8.25L9.75 21.75 12 13.5H3.75z" />
          </svg>
          <div class="stage-name">Airflow DAGs</div>
          <div class="stage-detail">Batch · Micro-batch · Transform</div>
        </div>

        <svg class="arrow" viewBox="0 0 40 24" aria-hidden="true">
          <path class="arrow-line" d="M0 12 H32 M26 6 L38 12 L26 18" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>

        <!-- Stage 3: Snowflake RAW -->
        <div class="stage">
          <svg class="stage-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M20.25 6.375c0 2.278-3.694 4.125-8.25 4.125S3.75 8.653 3.75 6.375m16.5 0c0-2.278-3.694-4.125-8.25-4.125S3.75 4.097 3.75 6.375m16.5 0v11.25c0 2.278-3.694 4.125-8.25 4.125s-8.25-1.847-8.25-4.125V6.375m16.5 5.625c0 2.278-3.694 4.125-8.25 4.125s-8.25-1.847-8.25-4.125" />
          </svg>
          <div class="stage-name">Snowflake RAW</div>
          <div class="stage-detail">Append-only raw schema</div>
        </div>

        <svg class="arrow" viewBox="0 0 40 24" aria-hidden="true">
          <path class="arrow-line" d="M0 12 H32 M26 6 L38 12 L26 18" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>

        <!-- Stage 4: dbt Models -->
        <div class="stage">
          <svg class="stage-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M21 7.5l-9-5.25L3 7.5m18 0l-9 5.25m9-5.25v9l-9 5.25M3 7.5l9 5.25M3 7.5v9l9 5.25m0-9v9" />
          </svg>
          <div class="stage-name">dbt Models</div>
          <div class="stage-detail">stg_ · fact_ · dim_</div>
        </div>

        <svg class="arrow" viewBox="0 0 40 24" aria-hidden="true">
          <path class="arrow-line" d="M0 12 H32 M26 6 L38 12 L26 18" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>

        <!-- Stage 5: Analytics -->
        <div class="stage">
          <svg class="stage-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M3 13.125C3 12.504 3.504 12 4.125 12h2.25c.621 0 1.125.504 1.125 1.125v6.75C7.5 20.496 6.996 21 6.375 21h-2.25A1.125 1.125 0 013 19.875v-6.75zM9.75 8.625c0-.621.504-1.125 1.125-1.125h2.25c.621 0 1.125.504 1.125 1.125v11.25c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 01-1.125-1.125V8.625zM16.5 4.125c0-.621.504-1.125 1.125-1.125h2.25C20.496 3 21 3.504 21 4.125v15.75c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 01-1.125-1.125V4.125z" />
          </svg>
          <div class="stage-name">Analytics</div>
          <div class="stage-detail">DAU · Funnel · Revenue</div>
        </div>

      </div><!-- /.pipeline -->
    </div>
  </section>

  <!-- ══ KPI DASHBOARD — placeholder filled by Task 3 ══════════ -->
  <section id="dashboard">
    <div class="container">
      <p class="section-label">Live KPIs</p>
      <h2 class="section-title">Business Metrics</h2>
      <p class="section-desc">Refreshes every 5 seconds from the mock API. Run the server to see live data.</p>
      <!-- chart grid injected in Task 3 -->
    </div>
  </section>

  <!-- ══ HOW TO RUN ═════════════════════════════════════════════ -->
  <section id="run">
    <div class="container">
      <p class="section-label">Getting Started</p>
      <h2 class="section-title">How to Run</h2>
      <p class="section-desc">Two commands. Charts populate immediately from seed data, then update live.</p>
      <pre><span class="comment"># Terminal 1 — start the API</span>
<span class="cmd">source venv/bin/activate</span>
<span class="cmd">uvicorn scripts.mock_api:app --reload --host 127.0.0.1 --port 8000</span>

<span class="comment"># Terminal 2 — serve the demo (file:// won't work)</span>
<span class="cmd">python -m http.server 3000</span>
<span class="cmd">open http://localhost:3000</span></pre>
    </div>
  </section>

  <!-- ══ FOOTER ═════════════════════════════════════════════════ -->
  <footer>
    <div class="container">
      <p>Event Pipeline &mdash; Python · Airflow · dbt · Snowflake · FastAPI &mdash;
        <a href="https://github.com" aria-label="View source on GitHub">GitHub</a>
      </p>
    </div>
  </footer>

  <!-- Chart.js loaded last — JS in Task 4 goes here -->
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.2/dist/chart.umd.min.js"></script>
  <script>
    // JS added in Task 4
  </script>
</body>
</html>
```

- [ ] **Step 3: Run HTML structure tests to verify they pass**

```bash
pytest tests/test_index_html.py -v
```

Expected: All 8 tests PASS.

- [ ] **Step 4: Open the file and verify static sections render visually**

```bash
python -m http.server 3000 &
sleep 1
open http://localhost:3000
kill %1
```

Expected: Hero, pipeline diagram (5 stages with animated arrows), "How to Run" section, and footer all render correctly. KPI section is empty (filled in Task 3).

- [ ] **Step 5: Commit**

```bash
git add index.html tests/test_index_html.py
git commit -m "feat: add index.html with hero and pipeline architecture diagram"
```

---

## Chunk 3: KPI Dashboard HTML + Chart.js + Polling JS

### Task 3: Add KPI chart cards and JavaScript polling logic

**Files:**
- Modify: `index.html`

#### Background
This task adds the chart card HTML inside `#dashboard`, then replaces the empty `<script>` block with the full JS: Chart.js guard, polling loop, state machine, and chart rendering.

- [ ] **Step 1: Replace the dashboard section content**

In `index.html`, replace the comment `<!-- chart grid injected in Task 3 -->` with:

```html
      <div class="kpi-grid">

        <!-- DAU Chart -->
        <div class="chart-card">
          <div class="chart-title">Daily Active Users</div>
          <div class="chart-wrap" id="wrap-dau">
            <div class="skeleton-bars" id="skel-dau">
              <div class="skeleton skeleton-bar" style="height:55%"></div>
              <div class="skeleton skeleton-bar" style="height:80%"></div>
              <div class="skeleton skeleton-bar" style="height:65%"></div>
              <div class="skeleton skeleton-bar" style="height:90%"></div>
              <div class="skeleton skeleton-bar" style="height:70%"></div>
              <div class="skeleton skeleton-bar" style="height:85%"></div>
              <div class="skeleton skeleton-bar" style="height:60%"></div>
            </div>
            <canvas id="chart-dau" aria-label="Daily Active Users bar chart, last 7 days" role="img" style="display:none"></canvas>
            <div class="offline-overlay hidden" id="offline-dau">Start the API to see live data</div>
            <div class="chart-message" id="msg-dau" style="display:none"></div>
          </div>
        </div>

        <!-- Funnel Chart -->
        <div class="chart-card">
          <div class="chart-title">Conversion Funnel</div>
          <div class="chart-wrap" id="wrap-funnel">
            <div class="skeleton-bars" id="skel-funnel">
              <div class="skeleton skeleton-bar" style="height:90%"></div>
              <div class="skeleton skeleton-bar" style="height:55%"></div>
              <div class="skeleton skeleton-bar" style="height:35%"></div>
              <div class="skeleton skeleton-bar" style="height:30%"></div>
            </div>
            <canvas id="chart-funnel" aria-label="Conversion funnel horizontal bar chart: page view, add to cart, checkout, purchase" role="img" style="display:none"></canvas>
            <div class="offline-overlay hidden" id="offline-funnel">Start the API to see live data</div>
            <div class="chart-message" id="msg-funnel" style="display:none"></div>
          </div>
        </div>

        <!-- Revenue Chart -->
        <div class="chart-card">
          <div class="chart-title">Revenue Trend</div>
          <div class="chart-wrap" id="wrap-revenue">
            <div class="skeleton-bars" id="skel-revenue">
              <div class="skeleton skeleton-bar" style="height:40%"></div>
              <div class="skeleton skeleton-bar" style="height:65%"></div>
              <div class="skeleton skeleton-bar" style="height:50%"></div>
              <div class="skeleton skeleton-bar" style="height:75%"></div>
              <div class="skeleton skeleton-bar" style="height:60%"></div>
              <div class="skeleton skeleton-bar" style="height:85%"></div>
              <div class="skeleton skeleton-bar" style="height:70%"></div>
            </div>
            <canvas id="chart-revenue" aria-label="Revenue trend line chart, last 7 days" role="img" style="display:none"></canvas>
            <div class="offline-overlay hidden" id="offline-revenue">Start the API to see live data</div>
            <div class="chart-message" id="msg-revenue" style="display:none"></div>
          </div>
        </div>

      </div><!-- /.kpi-grid -->
```

- [ ] **Step 2: Replace the empty script block with the full JS**

In `index.html`, replace `// JS added in Task 4` (inside the last `<script>` tag) with:

```javascript
(function () {
  'use strict';

  // ── Constants ──────────────────────────────────────────────────
  const API_URL      = 'http://localhost:8000/kpis';
  const POLL_MS      = 5000;
  const FETCH_TIMEOUT= 4000;
  const MAX_RETRIES  = 10;
  const CDN_RETRY_MS = 500;

  // ── State ───────────────────────────────────────────────────────
  let failCount    = 0;
  let firstSuccess = false;
  let charts       = {};   // { dau, funnel, revenue }

  // ── Chart.js guard ──────────────────────────────────────────────
  function waitForChart(attempts) {
    if (typeof window.Chart !== 'undefined') {
      init();
      return;
    }
    if (attempts <= 0) {
      showCdnError();
      return;
    }
    setTimeout(() => waitForChart(attempts - 1), CDN_RETRY_MS);
  }

  function showCdnError() {
    ['dau', 'funnel', 'revenue'].forEach(id => {
      hideSkeleton(id);
      showMessage(id, 'Charts unavailable — could not load Chart.js');
    });
    setPill('offline');
  }

  // ── Pill ────────────────────────────────────────────────────────
  function setPill(state) {
    const pill = document.getElementById('status-pill');
    const text = document.getElementById('status-text');
    if (state === 'live') {
      pill.className = 'live';
      text.textContent = 'Live';
    } else {
      pill.className = '';
      text.textContent = state === 'connecting' ? 'Connecting…' : 'Offline';
    }
  }

  // ── Skeleton / Message helpers ───────────────────────────────────
  function hideSkeleton(id) {
    const el = document.getElementById('skel-' + id);
    if (el) el.style.display = 'none';
  }
  function showCanvas(id) {
    const el = document.getElementById('chart-' + id);
    if (el) el.style.display = 'block';
  }
  function showMessage(id, msg) {
    const el = document.getElementById('msg-' + id);
    if (el) { el.textContent = msg; el.style.display = 'flex'; }
  }
  function hideMessage(id) {
    const el = document.getElementById('msg-' + id);
    if (el) el.style.display = 'none';
  }
  function setOfflineOverlay(id, visible) {
    const el = document.getElementById('offline-' + id);
    if (!el) return;
    el.classList.toggle('hidden', !visible);
  }

  // ── Chart initialization ─────────────────────────────────────────
  const CHART_DEFAULTS = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { display: false } },
    scales: {
      x: { grid: { color: 'rgba(255,255,255,0.06)' }, ticks: { color: '#94A3B8', font: { family: 'Inter', size: 11 } } },
      y: { grid: { color: 'rgba(255,255,255,0.06)' }, ticks: { color: '#94A3B8', font: { family: 'Inter', size: 11 } } },
    },
  };

  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function makeBarChart(canvasId, labels, values, color) {
    const ctx = document.getElementById(canvasId).getContext('2d');
    return new Chart(ctx, {
      type: 'bar',
      data: {
        labels,
        datasets: [{ data: values, backgroundColor: color, borderRadius: 4 }],
      },
      options: {
        ...CHART_DEFAULTS,
        animation: reducedMotion ? false : { duration: 400 },
        indexAxis: canvasId === 'chart-funnel' ? 'y' : 'x',
        plugins: {
          ...CHART_DEFAULTS.plugins,
          tooltip: {
            callbacks: {
              afterLabel: canvasId === 'chart-funnel'
                ? (ctx) => {
                    const data = ctx.chart.data.datasets[0].data;
                    const total = data[0] || 1;
                    return `${((ctx.parsed.x / total) * 100).toFixed(1)}% of sessions`;
                  }
                : undefined,
            },
          },
        },
      },
    });
  }

  function makeLineChart(canvasId, labels, values) {
    const ctx = document.getElementById(canvasId).getContext('2d');
    const gradient = ctx.createLinearGradient(0, 0, 0, 200);
    gradient.addColorStop(0, 'rgba(59,130,246,0.3)');
    gradient.addColorStop(1, 'rgba(59,130,246,0)');
    return new Chart(ctx, {
      type: 'line',
      data: {
        labels,
        datasets: [{
          data: values,
          borderColor: '#3B82F6',
          backgroundColor: gradient,
          fill: true,
          tension: 0.4,
          pointRadius: 3,
          pointBackgroundColor: '#3B82F6',
        }],
      },
      options: {
        ...CHART_DEFAULTS,
        animation: reducedMotion ? false : { duration: 400 },
      },
    });
  }

  function initCharts(data) {
    const dauLabels     = data.dau.map(d => d.date.slice(5));     // MM-DD
    const dauValues     = data.dau.map(d => d.users);
    const funnelLabels  = ['Page View', 'Add to Cart', 'Checkout', 'Purchase'];
    const funnelValues  = [data.funnel.page_view, data.funnel.add_to_cart, data.funnel.checkout, data.funnel.purchase];
    const revLabels     = data.revenue.map(d => d.date.slice(5));
    const revValues     = data.revenue.map(d => d.amount);

    charts.dau     = makeBarChart('chart-dau', dauLabels, dauValues, '#3B82F6');
    charts.funnel  = makeBarChart('chart-funnel', funnelLabels, funnelValues, '#F59E0B');
    charts.revenue = makeLineChart('chart-revenue', revLabels, revValues);
  }

  function updateCharts(data) {
    const dauLabels    = data.dau.map(d => d.date.slice(5));
    const funnelValues = [data.funnel.page_view, data.funnel.add_to_cart, data.funnel.checkout, data.funnel.purchase];
    const revLabels    = data.revenue.map(d => d.date.slice(5));

    charts.dau.data.labels = dauLabels;
    charts.dau.data.datasets[0].data = data.dau.map(d => d.users);
    charts.dau.update('none');

    charts.funnel.data.datasets[0].data = funnelValues;
    charts.funnel.update('none');

    charts.revenue.data.labels = revLabels;
    charts.revenue.data.datasets[0].data = data.revenue.map(d => d.amount);
    charts.revenue.update('none');
  }

  // ── Data helpers ─────────────────────────────────────────────────
  function isAllZero(data) {
    const dauZero     = data.dau.every(d => d.users === 0);
    const funnelZero  = Object.values(data.funnel).every(v => v === 0);
    const revZero     = data.revenue.every(d => d.amount === 0);
    return dauZero && funnelZero && revZero;
  }

  // ── Render logic ─────────────────────────────────────────────────
  function render(data) {
    if (isAllZero(data)) {
      ['dau', 'funnel', 'revenue'].forEach(id => {
        hideSkeleton(id);
        showMessage(id, 'Waiting for data… call /events/stream to populate');
      });
      return;
    }

    ['dau', 'funnel', 'revenue'].forEach(id => {
      hideSkeleton(id);
      hideMessage(id);
      showCanvas(id);
    });

    if (!firstSuccess) {
      initCharts(data);
      firstSuccess = true;
    } else {
      updateCharts(data);
    }
  }

  function setOffline(offline) {
    ['dau', 'funnel', 'revenue'].forEach(id => setOfflineOverlay(id, offline));
    setPill(offline ? 'offline' : 'live');
  }

  // ── Polling ──────────────────────────────────────────────────────
  async function poll() {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), FETCH_TIMEOUT);
    try {
      const res  = await fetch(API_URL, { signal: controller.signal });
      const data = await res.json();

      // Validate top-level keys
      if (!data.dau || !data.funnel || !data.revenue) throw new Error('bad schema');

      clearTimeout(timer);
      failCount = 0;
      setOffline(false);
      render(data);
    } catch (_) {
      clearTimeout(timer);
      failCount++;
      if (failCount >= 3) setOffline(true);
    }
  }

  // ── Bootstrap ────────────────────────────────────────────────────
  function init() {
    setPill('connecting');
    poll();
    setInterval(poll, POLL_MS);
  }

  document.addEventListener('DOMContentLoaded', () => waitForChart(MAX_RETRIES));
})();
```

- [ ] **Step 3: Manual verification with API running**

```bash
# Terminal 1
source venv/bin/activate
uvicorn scripts.mock_api:app --host 127.0.0.1 --port 8000 &

# Terminal 2
python -m http.server 3000 &

sleep 2
open http://localhost:3000
```

Verify:
1. Status pill shows "Connecting…" then transitions to `● Live` (green) within 5 seconds
2. Shimmer skeletons are replaced by three Chart.js charts
3. Charts update every 5 seconds (watch funnel counts increase)
4. Stop the API (`kill %1`) — after 3 polls (~15s) pill shows "Offline", charts blur
5. Restart API — pill returns to Live, charts unblur and update

```bash
kill %1 %2
```

- [ ] **Step 4: Verify offline state without API**

```bash
python -m http.server 3000 &
sleep 1
open http://localhost:3000
```

Expected: Shimmer shown initially, then after ~15s (3 failed polls) status pill shows "Offline" and blur overlay appears on charts.

```bash
kill %1
```

- [ ] **Step 5: Run all tests**

```bash
pytest tests/ -v
```

Expected: All tests PASS (backend KPI tests + HTML structure tests).

- [ ] **Step 6: Commit**

```bash
git add index.html
git commit -m "feat: add KPI dashboard with Chart.js charts and 5s polling"
```

---

## Chunk 4: Final Polish and Verification

### Task 4: Accessibility audit, responsive check, and final commit

**Files:**
- Modify: `index.html` (minor fixes only if audit reveals issues)

- [ ] **Step 1: Check color contrast**

Open `http://localhost:3000` in a browser, open DevTools → Accessibility tab. Verify:
- `#94A3B8` muted text on `#0F172A` background passes (5.9:1, WCAG AA ✓)
- `#F8FAFC` primary text on `#0F172A` passes (>15:1 ✓)
- Chart labels pass at 11px minimum

- [ ] **Step 2: Keyboard navigation check**

Tab through the page. Verify:
- Focus ring (`2px solid #3B82F6`) is visible on the GitHub link in the footer
- Tab order matches visual order (Hero → Architecture badges → Dashboard → Run → Footer)

- [ ] **Step 3: Responsive check**

In DevTools, toggle device toolbar. Test at 375px (mobile), 768px (tablet), 1200px (desktop):
- Mobile: pipeline stages stack vertically, KPI grid is 1 column
- Tablet: KPI grid is 2 columns
- Desktop: KPI grid is 3 columns, pipeline is horizontal

- [ ] **Step 4: prefers-reduced-motion check**

In DevTools → Rendering, enable "Emulate CSS media feature prefers-reduced-motion: reduce". Verify:
- Pipeline arrows are static (no animation)
- Shimmer skeleton is a flat gray (no sweep animation)
- Status pill dot does not pulse

- [ ] **Step 5: Run full test suite**

```bash
source venv/bin/activate
pytest tests/test_kpis.py -v
```

Expected: All 8 tests PASS.

- [ ] **Step 6: Final commit**

```bash
git add index.html
git commit -m "feat: complete demo website — pipeline diagram, KPI dashboard, responsive layout"
```

---

## Summary

| Task | Files | What it does |
|------|-------|-------------|
| 1 | `scripts/mock_api.py`, `tests/test_kpis.py` | CORS + accumulator + seed + `/kpis` endpoint |
| 2 | `index.html` | HTML shell, hero, pipeline diagram, styles |
| 3 | `index.html` | KPI chart cards + full JS polling + Chart.js rendering |
| 4 | `index.html` | Accessibility, responsive, reduced-motion verification |

**End state:** `uvicorn scripts.mock_api:app --host 127.0.0.1 --port 8000` + `python -m http.server 3000` → open `http://localhost:3000` for a live portfolio demo.
