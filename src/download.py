"""Phase 1: find open-access weight-loss reviews on Europe PMC and download their full text.

Run:  python src/download.py
Result: data/metadata.jsonl  +  data/raw_xml/PMCxxxxxxx.xml
Safe to re-run: articles already downloaded are skipped.
"""
import json
import time
from collections import Counter

import requests
from tqdm import tqdm

import config

API = "https://www.ebi.ac.uk/europepmc/webservices/rest"
FAILED_FILE = config.DATA_DIR / "failed_downloads.jsonl"
session = requests.Session()
session.headers["User-Agent"] = "rag-weight-loss-portfolio-project"


def search_articles():
    """Yield article metadata from the search API, page by page (cursorMark paging)."""
    cursor = "*"
    while True:
        params = {
            "query": config.SEARCH_QUERY,
            "resultType": "core",   # 'core' includes licence, abstract, authors
            "format": "json",
            "pageSize": 100,
            "cursorMark": cursor,
            "sort": "CITED desc",   # most-cited first = better-known evidence
        }
        resp = session.get(f"{API}/search", params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        results = data.get("resultList", {}).get("result", [])
        if not results:
            return
        yield from results
        next_cursor = data.get("nextCursorMark")
        if not next_cursor or next_cursor == cursor:
            return
        cursor = next_cursor


def to_metadata(art):
    """Keep only the fields we need later for citations."""
    return {
        "pmcid": art.get("pmcid"),
        "title": (art.get("title") or "").strip().rstrip("."),
        "authors": art.get("authorString", ""),
        "journal": art.get("journalInfo", {}).get("journal", {}).get("title", ""),
        "year": art.get("pubYear"),
        "doi": art.get("doi"),
        "license": (art.get("license") or "").lower(),
        "cited_by": art.get("citedByCount", 0),
        "url": f"https://europepmc.org/article/PMC/{art.get('pmcid')}",
    }


NCBI_EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"


def fetch(url, params=None):
    """GET with retries on rate limits / server errors. Returns (status, bytes)."""
    for attempt in range(4):
        try:
            resp = session.get(url, params=params, timeout=60)
        except requests.RequestException as exc:
            status, content = f"network error: {type(exc).__name__}", b""
        else:
            status, content = resp.status_code, resp.content
            if status not in (429, 500, 502, 503, 504):
                return status, content
        time.sleep(2 ** attempt)  # 1, 2, 4, 8 seconds
    return status, content


def has_full_text(xml):
    """True only if the XML really contains an article body, not just metadata."""
    return xml.lstrip().startswith(b"<") and b"<body" in xml


def download_xml(pmcid):
    """Try Europe PMC first, then NCBI PubMed Central. Returns (xml or None, reason)."""
    status, xml = fetch(f"{API}/{pmcid}/fullTextXML")
    time.sleep(0.35)
    if status == 200 and has_full_text(xml):
        return xml, "europepmc"
    epmc_reason = f"europepmc {status}" if status != 200 else "europepmc: no body"

    status, xml = fetch(NCBI_EFETCH, {"db": "pmc", "id": pmcid.removeprefix("PMC")})
    time.sleep(0.4)  # NCBI allows max 3 requests/second without an API key
    if status == 200 and has_full_text(xml):
        return xml, "ncbi"
    ncbi_reason = f"ncbi {status}" if status != 200 else "ncbi: no body"
    return None, f"{epmc_reason} | {ncbi_reason}"


def main():
    config.RAW_XML_DIR.mkdir(parents=True, exist_ok=True)

    # Load what we already have so re-runs continue where they stopped.
    known = {}
    if config.METADATA_FILE.exists():
        for line in config.METADATA_FILE.read_text(encoding="utf-8").splitlines():
            meta = json.loads(line)
            known[meta["pmcid"]] = meta

    print("Searching Europe PMC...")
    candidates = []
    skipped_license = 0
    for art in search_articles():
        meta = to_metadata(art)
        if not meta["pmcid"]:
            continue
        if meta["license"] not in config.ALLOWED_LICENSES:
            skipped_license += 1
            continue
        candidates.append(meta)
        if len(candidates) >= config.MAX_ARTICLES:
            break
    print(f"Found {len(candidates)} usable articles "
          f"(skipped {skipped_license} with a licence we don't use).")

    sources = Counter()
    reasons = Counter()
    failures = []
    with config.METADATA_FILE.open("a", encoding="utf-8") as meta_out:
        for meta in tqdm(candidates, desc="Downloading"):
            pmcid = meta["pmcid"]
            xml_path = config.RAW_XML_DIR / f"{pmcid}.xml"
            if pmcid in known and xml_path.exists():
                sources["already on disk"] += 1
                continue
            xml, source = download_xml(pmcid)
            if xml is None:
                reasons[source] += 1
                failures.append({"pmcid": pmcid, "title": meta["title"], "reason": source})
                continue
            sources[source] += 1
            xml_path.write_bytes(xml)
            if pmcid not in known:
                meta_out.write(json.dumps(meta, ensure_ascii=False) + "\n")
                known[pmcid] = meta

    with FAILED_FILE.open("w", encoding="utf-8") as f:
        for row in failures:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"\nDone. {len(known)} articles on disk.")
    print("Where they came from:", dict(sources))
    if failures:
        print(f"{len(failures)} failed. Reasons:")
        for reason, n in reasons.most_common():
            print(f"  {n:4d}  {reason}")
        print(f"Full list: {FAILED_FILE}")


if __name__ == "__main__":
    main()