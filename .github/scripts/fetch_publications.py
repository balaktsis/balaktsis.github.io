#!/usr/bin/env python3
"""Add new publications from OpenAlex to publications.json.

OpenAlex is used because Google Scholar blocks requests from GitHub's servers.
Existing entries are never changed or removed, so manual edits are safe. If
OpenAlex can't be read, the script exits non-zero and leaves the file untouched.
"""
import json
import sys
import unicodedata
from pathlib import Path

import requests

OPENALEX_AUTHOR_ID = "A5117308417"
OPENALEX_URL = "https://api.openalex.org/works"
PUBLICATIONS_FILE = Path(__file__).resolve().parents[2] / "publications.json"


def normalize(title):
    """Reduce a title to letters and digits, so case/punctuation don't matter."""
    return "".join(c for c in title.casefold() if c.isalnum())


def contains_greek(text):
    return any(unicodedata.name(c, "").startswith("GREEK") for c in text)


def fetch_works():
    response = requests.get(
        OPENALEX_URL,
        params={
            "filter": f"author.id:{OPENALEX_AUTHOR_ID}",
            "sort": "publication_date:desc",
            "per-page": 100,
        },
        timeout=30,
    )
    response.raise_for_status()
    works = [work for work in response.json()["results"] if work.get("title")]
    if not works:
        raise RuntimeError(f"OpenAlex lists no works for author {OPENALEX_AUTHOR_ID}")
    # Published versions first, so they win over a preprint with the same title.
    return sorted(works, key=lambda work: work.get("type") == "preprint")


def to_publication(work):
    source = (work.get("primary_location") or {}).get("source") or {}
    return {
        "title": work["title"],
        "authors": ", ".join(a["author"]["display_name"] for a in work["authorships"]),
        "venue": source.get("display_name") or "",
        "year": work.get("publication_year") or "",
        "link": work.get("doi") or work["id"],
    }


def main():
    data = json.loads(PUBLICATIONS_FILE.read_text(encoding="utf-8"))
    known = {normalize(pub["title"]) for pub in data["publications"]}

    works = fetch_works()
    print(f"Found {len(works)} publications on OpenAlex")

    added = 0
    for work in works:
        key = normalize(work["title"])
        if key in known or contains_greek(work["title"]):
            continue
        print(f"New: {work['title']}")
        data["publications"].append(to_publication(work))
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
