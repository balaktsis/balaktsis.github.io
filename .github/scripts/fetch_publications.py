#!/usr/bin/env python3
import json
import signal
import sys
import unicodedata
from functools import wraps

from scholarly import scholarly

sys.stdout.reconfigure(line_buffering=True)

DEFAULT_PUBLICATIONS = [{
    "title": "Determination of activity duration in business process mining",
    "authors": "Christos Balaktsis",
    "venue": "Bachelor Thesis, Aristotle University of Thessaloniki",
    "year": 2024,
    "link": "https://ikee.lib.auth.gr/record/358500"
}]
SCHOLAR_ID = "SC5NdrAAAAAJ"


class TimeoutError(Exception):
    pass


def timeout_handler(signum, frame):
    raise TimeoutError("Operation timed out")


def with_timeout(seconds):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            signal.signal(signal.SIGALRM, timeout_handler)
            signal.alarm(seconds)
            try:
                return func(*args, **kwargs)
            finally:
                signal.alarm(0)
        return wrapper
    return decorator


def contains_greek(text):
    return any(unicodedata.name(char, '').startswith('GREEK') for char in text)


def load_existing_publications():
    with open('publications.json', encoding='utf-8') as f:
        data = json.load(f)
    publications = data.get('publications')
    if not isinstance(publications, list):
        raise ValueError("publications.json must contain a publications list")
    return publications


def merge_publications(*publication_lists):
    merged = []
    seen_titles = set()
    for publications in publication_lists:
        for publication in publications:
            title = publication.get('title', '')
            if not isinstance(title, str) or not title.strip():
                continue
            normalized_title = ' '.join(title.split()).casefold()
            if normalized_title not in seen_titles:
                merged.append(publication)
                seen_titles.add(normalized_title)
    return merged


def fetch_publications():
    print("Searching Google Scholar author profile...")
    author = scholarly.search_author_id(SCHOLAR_ID)
    if not author:
        raise ValueError(f"Could not find author with ID: {SCHOLAR_ID}")

    scholarly.fill(author, sections=['publications'])
    if not author.get('publications'):
        raise ValueError("No publications found in author data")

    new_publications = []
    for i, pub in enumerate(author['publications'], 1):
        try:
            if not pub.get('bib'):
                print(f"Skipping publication {i}: no bibliographic data")
                continue

            with_timeout(30)(scholarly.fill)(pub)
            bib = pub.get('bib', {})
            venue = (bib.get('journal', '') or
                     bib.get('conference', '') or
                     bib.get('citation', '') or
                     bib.get('booktitle', '') or
                     bib.get('venue', '') or
                     bib.get('book', '') or
                     bib.get('container', '') or
                     bib.get('publisher', ''))
            if venue:
                venue = venue.replace('\n', ' ').strip().split(',')[0]

            authors = bib.get('author', '')
            if authors:
                authors = authors.replace(' and ', ', ')

            publication = {
                'title': bib.get('title', ''),
                'authors': authors,
                'venue': venue,
                'year': bib.get('pub_year', ''),
                'link': pub.get('pub_url', '')
            }
            if publication['title'] and not contains_greek(publication['title']):
                new_publications.append(publication)
            else:
                print(f"Skipping publication {i}: missing title or Greek title")
        except Exception as e:
            print(f"Warning: Failed to fetch publication {i} details: {e}")

    publications = merge_publications(
        DEFAULT_PUBLICATIONS,
        load_existing_publications(),
        new_publications,
    )
    with open('publications.json', 'w', encoding='utf-8') as f:
        json.dump({'publications': publications}, f, ensure_ascii=False, indent=2)
    print(f"Saved {len(publications)} publications")


if __name__ == "__main__":
    try:
        fetch_publications()
    except Exception as e:
        print(f"Publication fetch failed; existing data was not changed: {e}", file=sys.stderr)
        sys.exit(1)
