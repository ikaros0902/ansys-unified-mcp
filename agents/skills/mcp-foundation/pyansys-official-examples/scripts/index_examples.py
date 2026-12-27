"""讀取官方 PyAnsys 文件入口，輸出案例候選網址與擷取狀態。"""

import argparse
import csv
import json
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

SOURCES = Path(__file__).resolve().parent.parent / "references" / "sources.tsv"


def official_url(url):
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    host = parts.hostname or ""
    if parts.scheme != "https" or parts.netloc != host:
        return None
    if host != "docs.pyansys.com" and not host.endswith(".docs.pyansys.com"):
        return None
    return urlunsplit(parts._replace(query="", fragment=""))


class OfficialRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not official_url(newurl):
            raise URLError(f"Redirect outside official documentation: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class PageLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.hrefs.append(href)


def fetch(url):
    request = Request(url, headers={"User-Agent": "PyAnsysOfficialExampleIndex/1.0"})
    with build_opener(OfficialRedirects()).open(request, timeout=12) as response:
        if response.headers.get_content_type() != "text/html":
            raise ValueError(f"Expected HTML at {response.url}")
        content = response.read(5_000_001)
        if len(content) > 5_000_000:
            raise ValueError(f"HTML exceeds 5 MB at {response.url}")
        return response.url, content.decode(response.headers.get_content_charset() or "utf-8")


def example_path(url):
    path = urlsplit(url).path.lower()
    segments = path.removesuffix(".html").strip("/").split("/")
    gallery_dirs = {
        "example", "examples", "_examples", "auto_examples", "gallery_examples", "samples", "workflows",
    }
    return any(segment in gallery_dirs for segment in segments)


def leaf_candidate(url):
    name = urlsplit(url).path.rsplit("/", 1)[-1].lower()
    return name.endswith(".html") and name not in {"index.html", "examples.html", "example.html", "workflows.html"}


def documentation_version(url):
    parts = urlsplit(url).path.strip("/").split("/")
    if len(parts) >= 2 and parts[0] in {"version", "release"}:
        return tuple(parts[:2])


def scan(root, source_type, page_limit, loader=fetch):
    # 官方根站與手動核對的跨站 gallery 均由來源表明確列出。
    queue = deque([root])
    seen = {root}
    known_docs = set()
    candidates = {}
    pages = []
    while queue and len(pages) < page_limit:
        url = queue.popleft()
        try:
            resolved, html = loader(url)
            parser = PageLinks()
            parser.feed(html)
        except (OSError, ValueError) as error:
            pages.append({"url": url, "status": "fetch_error", "error": str(error)})
            continue

        pages.append({"url": url, "resolved_url": resolved, "status": "visited"})
        base_host = urlsplit(resolved).hostname
        base_version = documentation_version(resolved)
        for href in parser.hrefs:
            target = official_url(urljoin(resolved, href))
            if not target:
                continue
            path = urlsplit(target).path
            if not path.endswith(("/", ".html")):
                continue

            if source_type == "catalog":
                if urlsplit(target).hostname != base_host:
                    known_docs.add(target)
                continue

            if urlsplit(target).hostname != base_host or not example_path(target):
                continue
            if documentation_version(target) != base_version:
                continue
            if leaf_candidate(target):
                candidates.setdefault(target, resolved)
            if target not in seen:
                seen.add(target)
                queue.append(target)
    return {
        "root_status": pages[0]["status"],
        "pages": pages,
        "unvisited_urls": list(queue),
        "candidate_pages": [{"url": url, "found_on": candidates[url]} for url in sorted(candidates)],
        "linked_docs": sorted(known_docs),
    }


def main():
    parser = argparse.ArgumentParser(description="Index candidate pages from official PyAnsys documentation.")
    parser.add_argument("--sources", type=Path, default=SOURCES)
    parser.add_argument("--product", help="Only scan an exact product name")
    parser.add_argument("--page-limit", type=int, default=250, help="Maximum pages per source")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.page_limit < 1:
        parser.error("--page-limit must be positive")

    with args.sources.open(encoding="utf-8", newline="") as handle:
        sources = list(csv.DictReader(handle, delimiter="\t"))
    if args.product:
        sources = [source for source in sources if source["product"] == args.product]
    if not sources:
        parser.error("No matching source entries")
    if any(not official_url(source["url"]) for source in sources):
        parser.error("All source URLs must use official HTTPS documentation hosts")

    def run(source):
        return {**source, **scan(source["url"], source["kind"], args.page_limit)}

    with ThreadPoolExecutor(max_workers=4) as pool:
        snapshots = list(pool.map(run, sources))
    body = {"generated_at": datetime.now(timezone.utc).isoformat(), "sources": snapshots}
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(body, handle, ensure_ascii=False, indent=2)
        handle.write("\n")

    incomplete = any(
        snapshot["unvisited_urls"] or any(page["status"] == "fetch_error" for page in snapshot["pages"])
        for snapshot in snapshots
    )
    print(f"{len(snapshots)} sources scanned; snapshot written to {args.output}")
    return int(incomplete)


if __name__ == "__main__":
    raise SystemExit(main())
