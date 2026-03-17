# Demo Website Design Spec

**Project:** Event Pipeline Demo Website
**Date:** 2026-03-16
**Audience:** Hiring managers / recruiters (portfolio showcase)
**Approach:** Hybrid — static architecture explainer + live KPI charts via mock API

---

## 1. Goals

- Demonstrate the end-to-end analytics pipeline visually for a technical portfolio
- Show live KPI data (DAU, Conversion Funnel, Revenue) pulled from the running mock API
- Work as a single `index.html` file — no build step, no npm, no framework

---

## 2. Architecture

### Frontend
- Single file: `index.html` at the project root
- Pure HTML/CSS/JS — no framework, no bundler
- Chart.js loaded via CDN (`https://cdn.jsdelivr.net/npm/chart.js`) in a `<script>` tag before the closing `</body>`
- Inter font loaded via Google Fonts CDN (single `@import`)
- Polls `GET http://localhost:8000/kpis` (absolute URL) every 5 seconds with a 4-second `AbortController` timeout per request to prevent pile-up
- Served via `python -m http.server 3000`; opening as `file://` will cause CORS errors

**Chart.js load-order guard:** On `DOMContentLoaded`, check `window.Chart`. If undefined (CDN slow or blocked), poll for it every 500ms up to 10 attempts. If still undefined after 10 attempts, render fallback per §4 states. Do not start KPI polling until `window.Chart` is available.

### Backend Extension (`scripts/mock_api.py`)
Three additions appended after the existing routes — no changes to any existing code:

**1. CORS middleware** (added via `app.add_middleware` after `app = FastAPI(...)` is defined):
```python
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)
```
All existing routes are GET, so `allow_methods=["GET"]` does not break anything.

**2. In-memory accumulator** (module-level, added after `USER_IDS` / `PRODUCT_IDS` / `EVENT_TYPES`):
```python
from collections import deque
_accumulator: deque = deque(maxlen=10_000)  # ~2 MB worst case, intentional
```
The accumulator stores full event dicts produced by the existing `generate_random_event()` function. Seed population (200 events) runs once at module load:
```python
for _ in range(200):
    _accumulator.append(generate_random_event())
```
This ensures `/kpis` returns non-empty data immediately on startup.

The existing `get_event_stream` route is extended with one line — append each generated event to `_accumulator` before returning. The `Event` schema and response model are unchanged.

**3. `GET /kpis` endpoint** (new route, appended after `/health`):

Response always HTTP 200. Field names and types:

```json
{
  "dau": [
    { "date": "YYYY-MM-DD", "users": <int> }
  ],
  "funnel": {
    "page_view": <int>,
    "add_to_cart": <int>,
    "checkout": <int>,
    "purchase": <int>
  },
  "revenue": [
    { "date": "YYYY-MM-DD", "amount": <float> }
  ]
}
```

Aggregation rules:
- **Timezone:** all date bucketing uses UTC (`datetime.utcnow().date()`)
- **`dau`:** last 7 UTC calendar days (today through 6 days ago). Count distinct `user_id` per day from `event_timestamp` (ISO string, parsed via `datetime.fromisoformat`). Days with no events: `{ "date": "...", "users": 0 }`. Result sorted ascending by date.
- **`funnel`:** raw count of each `event_type` string across all events in accumulator. The four valid values are `page_view`, `add_to_cart`, `checkout`, `purchase` — these match the existing `EVENT_TYPES` list in `mock_api.py`. Missing types default to 0.
- **`revenue`:** last 7 UTC days. Sum `price` (float, may be `None`) for events where `event_type == "purchase"`. The `price` field comes from `generate_random_event()` — it is `None` for `page_view`/`checkout`; non-None for `purchase` and `add_to_cart`. Only `purchase` events are included. Empty days: `{ "date": "...", "amount": 0.0 }`. Result sorted ascending by date.
- **Empty accumulator** (defensive): all arrays empty, funnel values 0.

---

## 3. Page Structure

Sections top to bottom:

| # | Section | Description |
|---|---------|-------------|
| 1 | **Hero** | Project name, one-line description, tech stack badges (Python, Airflow, dbt, Snowflake, FastAPI) |
| 2 | **Pipeline Architecture** | Inline SVG flow diagram — 5 stage cards with inline SVG arrow connectors. Arrows use CSS `stroke-dashoffset` animation to suggest data flow. Disabled via `@media (prefers-reduced-motion: reduce)`. |
| 3 | **Live KPI Dashboard** | 3-column chart grid (responsive — see §6), auto-refreshes every 5s |
| 4 | **How to Run** | Two-command code block (see §9) |
| 5 | **Footer** | GitHub link, stack summary |

**Connection state pill** — fixed top-right, `z-index: 50`:
- `● Live` (green, CSS pulse keyframe) — last fetch succeeded
- `○ Offline` (muted gray, no animation) — 3 or more consecutive fetch failures
- Transition back to Live: on next successful fetch, reset failure counter, restore Live state, immediately re-render charts with fresh data

---

## 4. KPI Dashboard States

| Chart | Type | Max data points |
|-------|------|-----------------|
| Daily Active Users | Vertical bar (Chart.js) | 7 bars |
| Conversion Funnel | Horizontal bar + conversion % labels | 4 bars (fixed) |
| Revenue Trend | Line + 20% opacity area fill | 7 points |

**State precedence (evaluated in order on each poll response):**

1. **CDN failed** — `window.Chart` undefined after 10 retries: show `"Charts unavailable — could not load Chart.js"` text + raw numbers table (date/value pairs) inside each card. This ensures the demo remains useful even without Chart.js.
2. **Loading** — first render, no successful response yet: show shimmer placeholder (gray bars at 40% opacity via CSS animation). Removed when a response arrives (regardless of whether data is empty).
3. **Offline** — 3+ consecutive failures: apply `filter: blur(4px)` to chart canvas + overlay div with `"Start the API to see live data"`. Last fetched data stays visible behind blur.
4. **Empty** — response received, but all `dau` values are 0, all funnel values are 0, all `revenue` values are 0.0: show `"Waiting for data… the API is seeding events"` message inside chart card, no Chart.js canvas rendered.
5. **Normal** — data present: render Chart.js charts.

**Malformed response guard:** Wrap each `fetch` + JSON parse in try/catch. On parse error or missing top-level keys (`dau`, `funnel`, `revenue`), increment failure counter as if the request failed. Do not attempt to render partial data.

---

## 5. Visual Design

### Typography
- **Font:** Inter (300/400/500/600/700)
- **Import:** `@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap')`
- **Scale:** 2rem hero heading → 1.25rem section headings → 1rem body (minimum 16px on mobile)
- **Line height:** 1.6 body, 1.2 headings
- **Max line length:** 70ch for text blocks

### Color Palette (dark mode)
| Role | Hex |
|------|-----|
| Background | `#0F172A` |
| Surface / Cards | `#1E293B` |
| Border (default) | `rgba(255,255,255,0.08)` |
| Border (hover) | `#3B82F6` |
| Primary accent | `#3B82F6` |
| Highlight | `#F59E0B` |
| Text primary | `#F8FAFC` |
| Text muted | `#94A3B8` |

`#94A3B8` on `#0F172A` = 5.9:1 contrast ratio (WCAG AA ✓).

### Interactions
- Card hover: `border-color → #3B82F6`, `box-shadow: 0 4px 24px rgba(59,130,246,0.15)` — no layout shift
- All clickable elements: `cursor: pointer`
- Transitions: `150ms ease` for color/border/shadow; `200ms ease` for opacity
- `@media (prefers-reduced-motion: reduce)`: disables pipeline animation; Chart.js initialized with `animation: false`

### Icons
- Inline SVG only, Heroicons-style, `viewBox="0 0 24 24"`, `stroke-width="1.5"`
- No emojis as icons

### Z-index
| Element | Value |
|---------|-------|
| Page content, cards | 0 / 10 |
| Offline blur overlay | 20 |
| Connection state pill | 50 |

---

## 6. Responsive Breakpoints

| Viewport | KPI grid | Pipeline |
|----------|----------|---------|
| ≥ 1024px | 3 columns | Horizontal row |
| 768–1023px | 2 columns | Horizontal row |
| < 768px | 1 column | Vertical stack |

Container: `max-width: 1200px`, centered, `padding: 0 1.5rem`.

---

## 7. Accessibility

- Decorative inline SVGs: `aria-hidden="true"`
- Meaningful SVGs (tech badges, stage icons): `role="img"` + `aria-label="<name>"`
- All color contrast ≥ 4.5:1 (verified above)
- Visible focus rings: `outline: 2px solid #3B82F6; outline-offset: 2px` on `:focus-visible`
- Tab order matches visual DOM order
- `<canvas>` elements: static `aria-label` set once on initialization (e.g., `"Daily Active Users bar chart, last 7 days"`). Label is NOT updated on each poll — avoid screen reader noise. No live region used.
- `prefers-reduced-motion` respected for pipeline animation and Chart.js

---

## 8. Files Changed / Created

| File | Action |
|------|--------|
| `index.html` | Create |
| `scripts/mock_api.py` | Extend (append CORS + accumulator + seed + `/kpis`) |

No other files modified.

---

## 9. How to Run

```bash
# Terminal 1 — start the API on localhost only
source venv/bin/activate
uvicorn scripts.mock_api:app --reload --host 127.0.0.1 --port 8000

# Terminal 2 — serve the HTML (required — file:// breaks fetch + CORS)
python -m http.server 3000

# Open in browser
open http://localhost:3000
```

Charts populate immediately from 200 seed events. Calling `/events/stream` adds more live data.

---

## 10. Known Limitations

- `allow_origins=["*"]` — local demo only. Must be restricted + `--host` changed before any public deployment.
- KPI data is in-memory. Restarting the API resets to seed data only.
- Revenue is derived from `purchase` events with a non-null `price` field — does not reflect `mock_data/transactions/` CSV data.
- Seed data covers today's UTC date only — DAU chart will show 6 empty days + 1 populated day on first load.
