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
- Chart.js loaded via CDN for KPI visualizations
- Inter font loaded via Google Fonts CDN (single import)
- Polls `GET /kpis` every 5 seconds when API is reachable

### Backend Extension (`scripts/mock_api.py`)
Three additions, no structural changes to existing endpoints:

1. **CORS middleware** — `CORSMiddleware` with `allow_origins=["*"]` so the HTML file can call the API from `file://` or `localhost`
2. **In-memory event accumulator** — module-level list, max 10,000 events, populated as a side effect of existing `/events/stream` calls
3. **`GET /kpis` endpoint** — aggregates the accumulator and returns:

```json
{
  "dau": [{"date": "2026-03-16", "users": 42}],
  "funnel": {
    "page_view": 600,
    "add_to_cart": 200,
    "checkout": 100,
    "purchase": 100
  },
  "revenue": [{"date": "2026-03-16", "amount": 8420.50}]
}
```

DAU and revenue are bucketed by date from `event_timestamp`. Funnel counts raw event type totals from accumulator.

---

## 3. Page Structure

Sections top to bottom:

| # | Section | Description |
|---|---------|-------------|
| 1 | **Hero** | Project name, one-line description, tech stack badges (Python, Airflow, dbt, Snowflake, FastAPI) |
| 2 | **Pipeline Architecture** | CSS flex flow diagram — 5 stages with SVG arrow connectors and pulsing animation on data-flow arrows |
| 3 | **Live KPI Dashboard** | 3-column chart grid, auto-refreshes every 5s from `/kpis` |
| 4 | **How to Run** | Two-command code block: start API + open HTML |
| 5 | **Footer** | GitHub link, stack summary |

**Connection state pill** — fixed top-right:
- `● Live` (green, CSS pulse animation) — `/kpis` reachable
- `○ Offline` (gray) — API not running; charts show blurred placeholder with "Start the API to see live data"

---

## 4. KPI Dashboard

| Chart | Type | Data source |
|-------|------|-------------|
| Daily Active Users | Vertical bar (Chart.js) | `dau` array from `/kpis` |
| Conversion Funnel | Horizontal bar, 4 stages + % labels | `funnel` object from `/kpis` |
| Revenue Trend | Line chart, 20% opacity area fill | `revenue` array from `/kpis` |

Charts auto-refresh every 5 seconds. On first load before API connection, show skeleton placeholder.

---

## 5. Visual Design

### Typography
- **Font:** Inter (single family, weight variations only)
- **Import:** `@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap')`
- **Scale:** 32px hero heading → 20px section headings → 16px body (minimum)
- **Line height:** 1.6 body, 1.2 headings

### Color Palette (dark mode)
| Role | Hex |
|------|-----|
| Background | `#0F172A` |
| Surface / Cards | `#1E293B` |
| Primary accent | `#3B82F6` |
| Highlight / CTA | `#F59E0B` |
| Text primary | `#F8FAFC` |
| Text muted | `#94A3B8` |
| Border | `rgba(255,255,255,0.08)` |

### Interactions
- Card hover: border shifts to `#3B82F6`, subtle `box-shadow` lift — no layout shift
- All clickable elements: `cursor: pointer`
- Transitions: `150–200ms ease`
- `@media (prefers-reduced-motion: reduce)` disables all animations

### Icons
- Inline SVG only (Heroicons style, 24×24 viewBox)
- No emojis used as UI icons

---

## 6. Responsive Breakpoints
| Viewport | KPI grid | Pipeline diagram |
|----------|----------|-----------------|
| ≥ 1024px | 3 columns | Horizontal flow |
| 768–1023px | 2 columns | Horizontal flow |
| < 768px | 1 column | Vertical stack |

---

## 7. Accessibility
- All images/SVGs have `alt` or `aria-label`
- Color contrast ≥ 4.5:1 for body text
- Focus rings visible for keyboard navigation
- `prefers-reduced-motion` respected for animations and chart transitions

---

## 8. Files Changed / Created

| File | Action |
|------|--------|
| `index.html` | Create — demo website |
| `scripts/mock_api.py` | Extend — CORS + accumulator + `/kpis` endpoint |

No other files modified.

---

## 9. How to Run (end state)

```bash
# Terminal 1 — start the API
source venv/bin/activate
uvicorn scripts.mock_api:app --reload

# Terminal 2 (or just double-click)
open index.html
```

The `/kpis` endpoint accumulates data as the API runs. After ~30 seconds of uptime the charts populate meaningfully.
