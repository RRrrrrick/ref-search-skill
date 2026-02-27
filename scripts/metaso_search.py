#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Academic literature search script.
Supports: Metaso API (primary), OpenAlex (fallback), Semantic Scholar (abstract supplement).

Usage:
    python metaso_search.py "microplastics fish" --size 6
    python metaso_search.py "微塑料 鱼类" --source openalex --size 10
    python metaso_search.py "10.1021/acs.est.xxxxx" --abstract
"""

import sys
import io
import os
import json
import ssl
import re
import argparse
from urllib.request import Request, urlopen
from urllib.parse import quote, urlencode
from urllib.error import URLError, HTTPError

# === Fix Windows GBK encoding crash ===
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# === API Configuration (loaded from config.json) ===
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(SCRIPT_DIR, "..", "config.json")

def load_config():
    """Load API config from config.json."""
    try:
        with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        print("[ERROR] config.json not found. Run setup first.", file=sys.stderr)
        return {}
    except json.JSONDecodeError:
        print("[ERROR] config.json is invalid JSON.", file=sys.stderr)
        return {}

_cfg = load_config()
METASO_URL = _cfg.get("metaso_api_url", "https://metaso.cn/api/v1/search")
METASO_KEY = _cfg.get("metaso_api_key", "")

OPENALEX_URL = "https://api.openalex.org/works"
SEMANTIC_SCHOLAR_URL = "https://api.semanticscholar.org/graph/v1/paper"

# SSL context for HTTPS
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE


def http_post_json(url, data, headers=None, timeout=15):
    """Send POST request, return parsed JSON."""
    body = json.dumps(data).encode('utf-8')
    hdrs = {'Content-Type': 'application/json'}
    if headers:
        hdrs.update(headers)
    req = Request(url, data=body, headers=hdrs, method='POST')
    try:
        with urlopen(req, context=SSL_CTX, timeout=timeout) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except (URLError, HTTPError) as e:
        print(f"[ERROR] POST {url}: {e}", file=sys.stderr)
        return None


def http_get_json(url, timeout=15):
    """Send GET request, return parsed JSON."""
    req = Request(url, headers={'User-Agent': 'RefSearch/1.0'})
    try:
        with urlopen(req, context=SSL_CTX, timeout=timeout) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except (URLError, HTTPError) as e:
        print(f"[ERROR] GET {url}: {e}", file=sys.stderr)
        return None


# ============================================================
# Source 1: Metaso (Priority)
# ============================================================
def search_metaso(query, size=6):
    """Search via Metaso API. Returns list of dicts."""
    if not METASO_KEY:
        print("[WARN] Metaso API key not configured. Skipping.", file=sys.stderr)
        return []
    data = {
        "q": query,
        "scope": "scholar",
        "includeSummary": True,
        "size": size,
        "conciseSnippet": True
    }
    headers = {"Authorization": f"Bearer {METASO_KEY}"}
    result = http_post_json(METASO_URL, data, headers)
    if not result:
        return []

    items = []
    for s in result.get("scholars", []):
        items.append({
            "title": s.get("title", ""),
            "authors": s.get("authors", ""),
            "year": s.get("year", ""),
            "journal": s.get("journal", ""),
            "link": s.get("link", ""),
            "snippet": s.get("snippet", ""),
            "cited_by": s.get("citedCount", ""),
            "source": "metaso"
        })
    return items


# ============================================================
# Source 2: OpenAlex (Fallback)
# ============================================================
def search_openalex(query, size=10):
    """Search via OpenAlex API. Returns list of dicts."""
    params = urlencode({
        "search": query,
        "sort": "cited_by_count:desc",
        "per_page": size
    })
    url = f"{OPENALEX_URL}?{params}"
    result = http_get_json(url)
    if not result:
        return []

    items = []
    for w in result.get("results", []):
        authors = ", ".join(
            a.get("author", {}).get("display_name", "")
            for a in w.get("authorships", [])[:3]
        )
        if len(w.get("authorships", [])) > 3:
            authors += " et al."

        journal = ""
        loc = w.get("primary_location", {}) or {}
        src = loc.get("source", {}) or {}
        journal = src.get("display_name", "")

        items.append({
            "title": w.get("display_name", ""),
            "authors": authors,
            "year": w.get("publication_year", ""),
            "journal": journal,
            "link": w.get("doi", "") or "",
            "snippet": "",
            "cited_by": w.get("cited_by_count", 0),
            "source": "openalex"
        })
    return items


# ============================================================
# Source 3: Semantic Scholar (Abstract supplement)
# ============================================================
def extract_doi(link):
    """Extract DOI from a URL string."""
    if not link:
        return None
    match = re.search(r'(10\.\d{4,}/[^\s,]+)', link)
    return match.group(1).rstrip('.') if match else None


def fetch_abstract(doi):
    """Fetch abstract from Semantic Scholar by DOI."""
    if not doi:
        return None
    url = f"{SEMANTIC_SCHOLAR_URL}/DOI:{doi}?fields=title,abstract,year,citationCount"
    data = http_get_json(url)
    if data:
        return data.get("abstract")
    return None


def supplement_abstracts(items):
    """Fill missing snippets via Semantic Scholar."""
    for item in items:
        if len(item.get("snippet", "")) < 50:
            doi = extract_doi(item.get("link", ""))
            abstract = fetch_abstract(doi)
            if abstract:
                item["snippet"] = abstract
                item["abstract_source"] = "semantic_scholar"
    return items


# ============================================================
# Output Formatting
# ============================================================
def format_results(items, output="text"):
    """Format search results for display."""
    if output == "json":
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return

    if not items:
        print("[NO RESULTS]")
        return

    for i, item in enumerate(items, 1):
        print(f"\n{'='*60}")
        print(f"[{i}] {item.get('title', 'N/A')}")
        print(f"    Authors : {item.get('authors', 'N/A')}")
        print(f"    Year    : {item.get('year', 'N/A')}")
        print(f"    Journal : {item.get('journal', 'N/A')}")
        print(f"    Cited   : {item.get('cited_by', 'N/A')}")
        print(f"    DOI/Link: {item.get('link', 'N/A')}")
        print(f"    Source  : {item.get('source', 'N/A')}")
        snippet = item.get("snippet", "")
        if snippet:
            print(f"    Snippet : {snippet[:300]}")
    print(f"\n{'='*60}")
    print(f"Total: {len(items)} results")


# ============================================================
# Main CLI
# ============================================================
def main():
    parser = argparse.ArgumentParser(description="Academic literature search")
    parser.add_argument("query", help="Search keywords or DOI")
    parser.add_argument("--size", type=int, default=6, help="Number of results")
    parser.add_argument("--source", choices=["metaso", "openalex", "auto"],
                        default="auto", help="Search source")
    parser.add_argument("--abstract", action="store_true",
                        help="Supplement missing abstracts via Semantic Scholar")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    items = []

    if args.source in ("metaso", "auto"):
        print(f"[Metaso] Searching: {args.query}", file=sys.stderr)
        items = search_metaso(args.query, args.size)

    if not items and args.source in ("openalex", "auto"):
        print(f"[OpenAlex] Searching: {args.query}", file=sys.stderr)
        items = search_openalex(args.query, args.size)

    if args.abstract and items:
        print("[SemanticScholar] Supplementing abstracts...", file=sys.stderr)
        items = supplement_abstracts(items)

    fmt = "json" if args.json else "text"
    format_results(items, fmt)


if __name__ == "__main__":
    main()
