"""Static-UI contract: the demo must stay self-contained for GitHub Pages."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_pages_entrypoint_and_assets_exist():
    html = (ROOT / "index.html").read_text()
    assert "assets/styles.css" in html and "assets/app.js" in html and "assets/engine.js" in html
    assert (ROOT / "assets" / "styles.css").stat().st_size > 1000
    assert (ROOT / "assets" / "app.js").stat().st_size > 3000


def test_ui_features_present():
    html, js, css = ((ROOT / p).read_text() for p in ("index.html", "assets/app.js", "assets/styles.css"))
    for marker in ("history", "suggestions", "composer", "sidebar"):
        assert marker in html
    for marker in ("demoAnswer", "markdown", "localStorage", "api/chat/stream", "escapeHtml", "executeAction", "ChatEngine"):
        assert marker in js
    assert "@media" in css  # responsive


def test_no_external_runtime_dependencies():
    html = (ROOT / "index.html").read_text().replace("http://www.w3.org/2000/svg", "")
    assert "http://" not in html and "https://" not in html
