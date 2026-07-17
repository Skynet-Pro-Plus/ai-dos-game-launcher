from __future__ import annotations

import json
from pathlib import Path

from core.sources import (
    parse_classicdosgames_search_html,
    parse_ia_search_response,
    pick_best_zip_from_ia_metadata,
    pick_download_from_classic_page,
)

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_ia_search() -> None:
    data = json.loads((FIXTURES / "ia_search.json").read_text(encoding="utf-8"))
    results = parse_ia_search_response(data)
    assert len(results) == 2
    assert results[0].source == "internet_archive"
    assert results[0].source_id == "CommanderKeen1InvasionOfTheVorticons"
    assert "Keen" in results[0].title
    assert results[0].year == "1990"


def test_pick_best_ia_zip() -> None:
    meta = json.loads((FIXTURES / "ia_metadata.json").read_text(encoding="utf-8"))
    url, size = pick_best_zip_from_ia_metadata(meta, "CommanderKeen1InvasionOfTheVorticons")
    assert "CommanderKeen1.zip" in url
    assert size == 1_500_000
    assert "manual" not in url.lower()


def test_parse_classicdosgames_search() -> None:
    html = (FIXTURES / "classicdosgames_search.html").read_text(encoding="utf-8")
    results = parse_classicdosgames_search_html(html)
    titles = [r.title for r in results]
    assert "Commander Keen 1" in titles
    assert "Free DOS Puzzle" in titles
    assert "Commercial Only Title" not in titles
    assert all(r.source == "classicdosgames" for r in results)


def test_pick_classic_download() -> None:
    html = (FIXTURES / "classicdosgames_detail.html").read_text(encoding="utf-8")
    url, title = pick_download_from_classic_page(
        html, "https://classicdosgames.com/games/commander-keen-1/"
    )
    assert url.endswith("keen1.zip")
    assert "evil-piracy" not in url
    assert "Keen" in title
