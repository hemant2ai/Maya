"""Real-time external media stream connectors (Hacker News & arXiv AI Atom) with zero pip deps."""

from __future__ import annotations

import html
import json
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from typing import Any

USER_AGENT = "Universe-Within-Universe/1.0 (+https://github.com/hemant2ai/Universe-Within-Universe)"
HN_BASE = "https://hacker-news.firebaseio.com/v0"
ARXIV_ATOM_NS = {"atom": "http://www.w3.org/2005/Atom"}


def _fetch_text(url: str, timeout: int = 8) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _fetch_json(url: str, timeout: int = 8) -> Any:
    return json.loads(_fetch_text(url, timeout=timeout))


def _clean_text(raw: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw or ""))).strip()


def fetch_hn_stream(
    limit: int = 8,
    kind: str = "topstories",
    fetch_json: Any = _fetch_json,
) -> list[dict[str, str]]:
    """Fetch live stories from Hacker News Firebase real-time API."""
    ids = fetch_json(f"{HN_BASE}/{kind}.json")
    if not isinstance(ids, list):
        return []
    targets = [int(i) for i in ids[: max(1, min(limit, 20))] if str(i).isdigit()]

    def _get_item(sid: int) -> dict[str, Any] | None:
        try:
            d = fetch_json(f"{HN_BASE}/item/{sid}.json")
            return d if isinstance(d, dict) else None
        except Exception:
            return None

    out: list[dict[str, str]] = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for item in pool.map(_get_item, targets):
            if not item or item.get("deleted") or item.get("dead"):
                continue
            title = _clean_text(str(item.get("title") or ""))
            if not title:
                continue
            sid = item.get("id")
            url = str(item.get("url") or f"https://news.ycombinator.com/item?id={sid}").strip()
            body = _clean_text(str(item.get("text") or ""))
            score = int(item.get("score") or 0)
            by = str(item.get("by") or "hn-anon").strip()
            desc = f"{body[:240]} (HN score {score}, source {url})".strip() if body else f"{title} — live Hacker News signal (score {score})."
            out.append(
                {
                    "external_key": f"hn:{sid}",
                    "source_stream": "hackernews",
                    "title": title,
                    "text": desc,
                    "author_id": f"hn:{by}",
                    "source_url": url,
                }
            )
    return out


def fetch_arxiv_stream(
    category: str = "cs.AI",
    limit: int = 6,
    fetch_text: Any = _fetch_text,
) -> list[dict[str, str]]:
    """Fetch latest live preprints from arXiv Atom API."""
    url = f"https://export.arxiv.org/api/query?search_query=cat:{category}&sortBy=submittedDate&sortOrder=descending&max_results={max(1, min(limit, 15))}"
    raw_xml = fetch_text(url)
    root = ET.fromstring(raw_xml)
    out: list[dict[str, str]] = []
    for entry in root.findall("atom:entry", ARXIV_ATOM_NS):
        aid = (entry.findtext("atom:id", default="", namespaces=ARXIV_ATOM_NS) or "").strip()
        title = _clean_text(entry.findtext("atom:title", default="", namespaces=ARXIV_ATOM_NS))
        summary = _clean_text(entry.findtext("atom:summary", default="", namespaces=ARXIV_ATOM_NS))
        author_el = entry.find("atom:author/atom:name", ARXIV_ATOM_NS)
        author = _clean_text(author_el.text if author_el is not None and author_el.text else "arxiv-research")
        if not title or not aid:
            continue
        short_id = aid.rsplit("/", 1)[-1]
        out.append(
            {
                "external_key": f"arxiv:{short_id}",
                "source_stream": f"arxiv:{category}",
                "title": title,
                "text": summary[:320] or title,
                "author_id": f"arxiv:{author}",
                "source_url": aid,
            }
        )
    return out


def poll_realtime_streams(
    seen_keys: set[str],
    *,
    sources: tuple[str, ...] = ("hn", "arxiv"),
    fetch_json: Any = _fetch_json,
    fetch_text: Any = _fetch_text,
) -> list[dict[str, str]]:
    """Collect fresh unseen real-time stimuli across configured live external streams."""
    batches: list[list[dict[str, str]]] = []
    if "hn" in sources:
        try:
            batches.append([x for x in fetch_hn_stream(limit=8, fetch_json=fetch_json) if x["external_key"] not in seen_keys])
        except Exception:
            pass
    if "arxiv" in sources:
        try:
            batches.append([x for x in fetch_arxiv_stream(category="cs.AI", limit=6, fetch_text=fetch_text) if x["external_key"] not in seen_keys])
        except Exception:
            pass

    # Interleave feeds cleanly so both Hacker News and arXiv papers enter ticks continuously
    merged: list[dict[str, str]] = []
    max_len = max((len(b) for b in batches), default=0)
    for i in range(max_len):
        for b in batches:
            if i < len(b):
                merged.append(b[i])
    return merged
