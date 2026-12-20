"""HTML and SVG output: well-formedness, no external URLs, escaping and contrast."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

from dora_pulse.analysis import analyze
from dora_pulse.charts import CHARTS, STYLE, histogram
from dora_pulse.cli import main
from dora_pulse.contrast import contrast
from dora_pulse.htmlreport import BADGES, PALETTE, render_html, render_service_html
from dora_pulse.loader import load_team
from dora_pulse.models import Config
from tests.conftest import SMALL

VOID = {"meta", "br", "hr", "img", "input", "link", "line", "rect"}


class Balance(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.stack: list[str] = []
        self.titles = 0
        self.bad = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "title":
            self.titles += 1
        if tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID:
            return
        if not self.stack or self.stack.pop() != tag:
            self.bad = True


def analysis():  # type: ignore[no-untyped-def]
    return analyze(load_team(SMALL), Config(as_of=date(2025, 3, 31)))


def test_html_wellformed_and_offline() -> None:
    a = analysis()
    for page in (render_html(a, True), render_service_html(a, "api")):
        parser = Balance()
        parser.feed(page)
        assert not parser.bad and not parser.stack
        assert "http://" not in page and "https://" not in page and "xmlns" not in page and "<script" not in page
    page = render_html(a)
    assert page.count("<svg") == 3 and page.count("<title id=") == 3
    assert page.count("<table") >= 4 and "ELITE" not in page and "LOW" in page


def test_escaping_of_hostile_text() -> None:
    a = analysis()
    a.warnings.append('<script>alert("x")</script> & "q"')
    page = render_html(a)
    assert "<script>alert" not in page and "&lt;script&gt;" in page and "&amp;" in page


def test_histogram_bins() -> None:
    assert histogram([0, 23.9, 24, 71.9, 72, 167.9, 168, 335.9, 336, 900]) == [
        ("0-24 h", 2), ("24-72 h", 2), ("72-168 h", 2), ("168-336 h", 2), ("336+ h", 2)]


def test_svg_files_parse(tmp_path: Path) -> None:
    out = tmp_path / "o"
    args = ["analyze", str(SMALL), "--as-of", "2025-03-31", "--out-dir", str(out), "--formats", "md,html", "--per-service", "--svg"]
    assert main(args) == 0
    base = out / "small"
    assert (base / "report.html").is_file() and (base / "services" / "api.html").is_file()
    for name in CHARTS:
        text = (base / "charts" / f"{name}.svg").read_text(encoding="utf-8")
        root = ET.fromstring(text)
        assert root.tag == "{http://www.w3.org/2000/svg}svg"
        assert root.find("{http://www.w3.org/2000/svg}title") is not None and root.find("{http://www.w3.org/2000/svg}desc") is not None


def test_palette_contrast() -> None:
    for mode, p in PALETTE.items():
        assert contrast(p["text"], p["bg"]) >= 7, mode
        assert contrast(p["muted"], p["bg"]) >= 7, mode
        assert contrast(p["link"], p["bg"]) >= 7, mode
        assert contrast(p["bar"], p["bg"]) >= 3 and contrast(p["fail"], p["bg"]) >= 3, mode
    for band, color in BADGES.items():
        assert contrast("#ffffff", color) >= 7, band
    assert contrast("#111111", "#f0f0f0") >= 7 and contrast("#f2f2f2", "#1e1e1e") >= 7
    assert contrast("#111111", "#ffffff") > 18
    assert "#1f5fa8" in STYLE
