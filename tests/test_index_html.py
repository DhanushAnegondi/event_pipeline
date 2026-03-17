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
