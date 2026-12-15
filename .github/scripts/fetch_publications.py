#!/usr/bin/env python3
"""Add new Google Scholar publications to publications.json.

Existing entries are never changed or removed, so manual edits are safe. If
Scholar can't be read, the script exits non-zero and leaves the file untouched.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

SCHOLAR_ID = "SC5NdrAAAAAJ"
SCHOLAR_URL = "https://scholar.google.com/citations"
OPENALEX_URL = "https://api.openalex.org/works"
PUBLICATIONS_FILE = Path(__file__).resolve().parents[2] / "publications.json"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
)


def normalize(title):
    """Reduce a title to letters and digits, so case/punctuation don't matter."""
    return "".join(c for c in title.casefold() if c.isalnum())


def contains_greek(text):
    return any(unicodedata.name(c, "").startswith("GREEK") for c in text)


def fetch_scholar():
    """Read the profile's list page.

    The per-paper detail pages redirect automated clients, so they aren't used.
    """
    response = requests.get(
        SCHOLAR_URL,
        params={"user": SCHOLAR_ID, "hl": "en", "sortby": "pubdate", "pagesize": 100},
        headers={"User-Agent": USER_AGENT},
        timeout=30,
    )
    response.raise_for_status()

    publications = []
    for row in BeautifulSoup(response.text, "html.parser").select("tr.gsc_a_tr"):
        title = row.select_one("a.gsc_a_at")
        if title is None:
            continue
        authors, venue = [div.get_text() for div in row.select(".gs_gray")][:2]
        year = row.select_one(".gsc_a_y").get_text(strip=True)
        publications.append({
            "title": title.get_text(strip=True),
            "authors": authors,
            # "Process Science 2 (1), 6, 2025" -> "Process Science"
            "venue": re.sub(r"\s+\d+(\s*\(.*?\))?$", "", venue.split(",")[0]).strip(),
            "year": int(year) if year.isdigit() else "",
            "link": urljoin(SCHOLAR_URL, title["href"]),
        })

    if not publications:
        raise RuntimeError("No publications on the Scholar page (blocked or layout changed)")
    return publications


def add_details(pub):
    """Fill in full author names, DOI link and missing venue from OpenAlex."""
    try:
        response = requests.get(
            OPENALEX_URL,
            params={"search": re.sub(r"[^\w\s-]", " ", pub["title"]), "per-page": 10},
            timeout=30,
        )
        response.raise_for_status()
        matches = [
            work for work in response.json()["results"]
            if normalize(work.get("title") or "") == normalize(pub["title"])
        ]
    except (requests.RequestException, ValueError, KeyError) as e:
        print(f"  OpenAlex lookup failed, using Scholar data only: {e}")
        return pub
    if not matches:
        print("  Not in OpenAlex, using Scholar data only")
        return pub

    # Prefer the published version over a preprint of the same paper.
    work = min(matches, key=lambda w: w.get("type") == "preprint")
    authors = ", ".join(a["author"]["display_name"] for a in work.get("authorships", []))
    source = (work.get("primary_location") or {}).get("source") or {}
    return {
        **pub,
        "authors": authors or pub["authors"],
        "venue": pub["venue"] or source.get("display_name") or "",
        "year": pub["year"] or work.get("publication_year") or "",
        "link": work.get("doi") or pub["link"],
    }


def main():
    data = json.loads(PUBLICATIONS_FILE.read_text(encoding="utf-8"))
    known = {normalize(pub["title"]) for pub in data["publications"]}

    scholar = fetch_scholar()
    print(f"Found {len(scholar)} publications on Google Scholar")

    added = 0
    for pub in scholar:
        key = normalize(pub["title"])
        if key in known or contains_greek(pub["title"]):
            continue
        print(f"New: {pub['title']}")
        data["publications"].append(add_details(pub))
        known.add(key)
        added += 1

    if added:
        PUBLICATIONS_FILE.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(f"Added {added} new publication(s)")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        sys.exit(f"Fetch failed, publications.json left unchanged: {e}")
