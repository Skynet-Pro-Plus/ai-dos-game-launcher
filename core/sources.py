"""Legitimate free-source search and download (Internet Archive + classicdosgames)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import quote_plus, urljoin
from urllib.request import Request, urlopen

USER_AGENT = "AI-DOS-Game-Launcher/1.0 (educational; +legitimate freeware/shareware only)"
IA_SEARCH = "https://archive.org/advancedsearch.php"
IA_METADATA = "https://archive.org/metadata/"
IA_DOWNLOAD = "https://archive.org/download/"
CLASSIC_BASE = "https://www.classicdosgames.com/"

ProgressCb = Callable[[str, int], None]


@dataclass(frozen=True)
class SearchResult:
    title: str
    source: str  # "internet_archive" | "classicdosgames"
    source_id: str
    year: str = ""
    size_bytes: int = 0
    detail_url: str = ""
    download_url: str = ""
    license_hint: str = ""

    def size_label(self) -> str:
        if self.size_bytes <= 0:
            return "—"
        mb = self.size_bytes / (1024 * 1024)
        if mb >= 1:
            return f"{mb:.1f} MB"
        kb = self.size_bytes / 1024
        return f"{kb:.0f} KB"


def search_all(query: str, *, max_per_source: int = 12) -> list[SearchResult]:
    """Search both sources; failures in one source do not block the other."""
    results: list[SearchResult] = []
    errors: list[str] = []
    try:
        results.extend(search_internet_archive(query, rows=max_per_source))
    except Exception as exc:  # noqa: BLE001 — surface later if both fail
        errors.append(f"Internet Archive: {exc}")
    try:
        results.extend(search_classicdosgames(query, limit=max_per_source))
    except Exception as exc:  # noqa: BLE001
        errors.append(f"classicdosgames: {exc}")
    if not results and errors:
        raise RuntimeError("; ".join(errors))
    return results


def search_internet_archive(query: str, *, rows: int = 12) -> list[SearchResult]:
    q = (
        f'mediatype:software AND collection:(softwarelibrary_msdos*) '
        f'AND ({_ia_query_terms(query)})'
    )
    # Build query string manually for repeated fl[] / sort[] keys.
    qs = (
        f"q={quote_plus(q)}"
        f"&fl[]=identifier&fl[]=title&fl[]=year&fl[]=item_size"
        f"&sort[]=downloads+desc"
        f"&rows={rows}&page=1&output=json"
    )
    url = f"{IA_SEARCH}?{qs}"
    data = _http_json(url)
    return parse_ia_search_response(data)


def parse_ia_search_response(data: dict) -> list[SearchResult]:
    docs = ((data.get("response") or {}).get("docs")) or []
    results: list[SearchResult] = []
    for doc in docs:
        identifier = str(doc.get("identifier") or "").strip()
        if not identifier:
            continue
        title = str(doc.get("title") or identifier).strip()
        year = str(doc.get("year") or "").strip()
        size = int(doc.get("item_size") or 0)
        results.append(
            SearchResult(
                title=title,
                source="internet_archive",
                source_id=identifier,
                year=year,
                size_bytes=size,
                detail_url=f"https://archive.org/details/{identifier}",
            )
        )
    return results


def resolve_ia_download(identifier: str) -> tuple[str, int]:
    """Return (download_url, size) for the best .zip in an IA item."""
    meta = _http_json(f"{IA_METADATA}{quote_plus(identifier)}")
    return pick_best_zip_from_ia_metadata(meta, identifier)


def pick_best_zip_from_ia_metadata(meta: dict, identifier: str) -> tuple[str, int]:
    files = meta.get("files") or []
    zips: list[tuple[str, int, int]] = []
    for entry in files:
        name = str(entry.get("name") or "")
        if not name.lower().endswith(".zip"):
            continue
        # Skip metadata/derivative noise when possible
        lower = name.lower()
        if lower.endswith("_files.zip") or "meta" in lower and lower.count("/") == 0:
            continue
        try:
            size = int(entry.get("size") or 0)
        except (TypeError, ValueError):
            size = 0
        # Prefer game-looking archives over tiny extras
        score = size
        if any(x in lower for x in ("manual", "hint", "map", "adoc", "txt")):
            score -= 10_000_000
        zips.append((name, size, score))
    if not zips:
        raise RuntimeError(f"No .zip files found for Internet Archive item '{identifier}'.")
    zips.sort(key=lambda t: -t[2])
    name, size, _ = zips[0]
    url = f"{IA_DOWNLOAD}{identifier}/{quote_plus(name)}"
    # quote_plus on path segments can break slashes; handle nested names carefully
    if "/" in name:
        parts = "/".join(quote_plus(p) for p in name.split("/"))
        url = f"{IA_DOWNLOAD}{identifier}/{parts}"
    return url, size


def search_classicdosgames(query: str, *, limit: int = 12) -> list[SearchResult]:
    # The site's title search is a POST form (name="Title") to /searchresult.html.
    search_url = f"{CLASSIC_BASE}searchresult.html"
    html = _http_text(search_url, data=f"Title={quote_plus(query)}".encode("ascii"))
    return parse_classicdosgames_search_html(html, limit=limit)


def parse_classicdosgames_search_html(html: str, *, limit: int = 12) -> list[SearchResult]:
    parser = _ClassicSearchParser()
    parser.feed(html)
    results: list[SearchResult] = []
    for item in parser.items:
        license_hint = item.get("license", "").lower()
        # Prefer freeware/shareware; skip obvious commercial-only markers when present
        if license_hint and not any(
            k in license_hint for k in ("freeware", "shareware", "free", "public domain", "pd")
        ):
            if any(k in license_hint for k in ("commercial", "abandonware")):
                continue
        href = item.get("href") or ""
        title = item.get("title") or ""
        if not href or not title:
            continue
        abs_url = urljoin(CLASSIC_BASE, href)
        source_id = href.strip("/")
        results.append(
            SearchResult(
                title=title.strip(),
                source="classicdosgames",
                source_id=source_id,
                year=item.get("year", ""),
                detail_url=abs_url,
                license_hint=item.get("license", ""),
            )
        )
        if len(results) >= limit:
            break
    return results


def resolve_classicdosgames_download(detail_url: str) -> tuple[str, str]:
    """
    Return (download_url, title_hint) from a classicdosgames game page.
    Only follows zip/download links on the same site.
    """
    html = _http_text(detail_url)
    return pick_download_from_classic_page(html, detail_url)


def pick_download_from_classic_page(html: str, page_url: str) -> tuple[str, str]:
    parser = _ClassicDownloadParser()
    parser.feed(html)
    title = parser.title or ""
    for href in parser.links:
        lower = href.lower()
        if not (lower.endswith(".zip") or "download" in lower):
            continue
        abs_url = urljoin(page_url, href)
        # Stay on classicdosgames / known free hosts only — no random third-party piracy domains
        host = abs_url.split("/")[2].lower() if "://" in abs_url else ""
        allowed = (
            "classicdosgames.com" in host
            or host.endswith("archive.org")
            or host in {"", "localhost"}
        )
        if not allowed:
            continue
        return abs_url, title
    raise RuntimeError("No freeware/shareware zip download link found on that page.")


def download_file(
    url: str,
    dest: Path,
    progress_cb: ProgressCb | None = None,
) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=120) as resp:
        total = int(resp.headers.get("Content-Length") or 0)
        tmp = dest.with_suffix(dest.suffix + ".partial")
        read = 0
        with tmp.open("wb") as out:
            while True:
                buf = resp.read(256 * 1024)
                if not buf:
                    break
                out.write(buf)
                read += len(buf)
                if progress_cb:
                    if total > 0:
                        pct = int(100 * read / total)
                        progress_cb(f"Downloaded {read // 1024} KB…", pct)
                    else:
                        progress_cb(f"Downloaded {read // 1024} KB…", 50)
        tmp.replace(dest)
    return dest


def _ia_query_terms(query: str) -> str:
    terms = [t for t in re.split(r"\s+", query.strip()) if t]
    if not terms:
        return 'title:"dos"'
    if len(terms) == 1:
        return f"(title:({terms[0]}) OR {terms[0]})"
    joined = " AND ".join(terms)
    return f"(title:({joined}) OR ({joined}))"


def _http_json(url: str) -> dict:
    text = _http_text(url)
    return json.loads(text)


def _http_text(url: str, *, data: bytes | None = None) -> str:
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = Request(url, data=data, headers=headers)
    try:
        with urlopen(req, timeout=45) as resp:
            charset = resp.headers.get_content_charset() or "utf-8"
            return resp.read().decode(charset, errors="replace")
    except HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code} for {url}") from exc
    except URLError as exc:
        raise RuntimeError(f"Network error: {exc.reason}") from exc


class _ClassicSearchParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.items: list[dict[str, str]] = []
        self._in_link = False
        self._href = ""
        self._title_parts: list[str] = []
        self._capture_text = False
        self._current: dict[str, str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ad = {k: (v or "") for k, v in attrs}
        if tag == "a":
            href = ad.get("href", "")
            # Game pages look like /games/something/ or /game/something/
            if re.search(r"/(games?)/[^/]+/?", href, re.I):
                self._in_link = True
                self._href = href
                self._title_parts = []
                self._capture_text = True
                # Result links carry the license as the anchor class (e.g. "Shareware").
                self._current = {
                    "href": href,
                    "title": "",
                    "year": "",
                    "license": ad.get("class", ""),
                }

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._in_link and self._current is not None:
            title = "".join(self._title_parts).strip()
            if title and len(title) > 1:
                self._current["title"] = title
                # de-dupe by href
                if not any(i.get("href") == self._current["href"] for i in self.items):
                    self.items.append(self._current)
            self._in_link = False
            self._capture_text = False
            self._current = None

    def handle_data(self, data: str) -> None:
        if self._capture_text:
            self._title_parts.append(data)
            return
        # Opportunistic license/year from nearby text (never while inside a title link)
        if self.items:
            lower = data.lower()
            if any(
                k in lower
                for k in (
                    "shareware",
                    "freeware",
                    "public domain",
                    "commercial",
                    "abandonware",
                )
            ):
                self.items[-1]["license"] = data.strip()
            m = re.search(r"\b(19\d{2}|20\d{2})\b", data)
            if m and not self.items[-1].get("year"):
                self.items[-1]["year"] = m.group(1)


class _ClassicDownloadParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.title = ""
        self._in_title = False
        self._title_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ad = {k: (v or "") for k, v in attrs}
        if tag == "a":
            href = ad.get("href", "")
            if href:
                self.links.append(href)
        if tag == "h1":
            self._in_title = True
            self._title_parts = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "h1" and self._in_title:
            self.title = "".join(self._title_parts).strip()
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_parts.append(data)
