"""
Scraper tool.

Fetches a URL and extracts readable body text, stripping nav/script/style/ads.
Deliberately dependency-light (requests + BeautifulSoup) so it's easy to run
anywhere without extra system libraries.

Many sites 403/406 generic scrapers with no Accept/Accept-Language headers or
block on TLS/user-agent fingerprints; this uses a fuller header set to reduce
that, and always reports *why* a page was skipped so failures are diagnosable
instead of silently vanishing.
"""
from typing import Optional, Tuple, List
import requests
from bs4 import BeautifulSoup

from notes_agent.notes_agent.config import REQUEST_TIMEOUT, MAX_CHARS_PER_PAGE, MIN_CHARS_PER_PAGE, VERBOSE

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

STRIP_TAGS = ["script", "style", "nav", "footer", "header", "aside", "form", "noscript", "iframe"]


def _log(msg: str):
    if VERBOSE:
        print(f"[scraper] {msg}")


def scrape_url(url: str) -> Tuple[Optional[dict], str]:
    """
    Fetch `url` and return (doc, reason).
    doc is {"url", "title", "content"} on success, else None.
    reason explains why it was skipped when doc is None.
    """
    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT, allow_redirects=True)

        if resp.status_code != 200:
            reason = f"HTTP {resp.status_code}"
            _log(f"{url} -> skipped ({reason})")
            return None, reason

        content_type = resp.headers.get("Content-Type", "")
        # Be lenient: some servers omit/mislabel Content-Type. Only hard-skip
        # when it's explicitly something non-HTML (pdf, image, json, etc.).
        if content_type and "html" not in content_type.lower() and "text/plain" not in content_type.lower():
            reason = f"non-HTML content-type ({content_type})"
            _log(f"{url} -> skipped ({reason})")
            return None, reason

        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(STRIP_TAGS):
            tag.decompose()

        title = soup.title.string.strip() if soup.title and soup.title.string else url

        main = soup.find("article") or soup.find("main") or soup.body or soup
        text = main.get_text(separator="\n")

        lines = [ln.strip() for ln in text.splitlines()]
        lines = [ln for ln in lines if ln]
        clean_text = "\n".join(lines)

        if len(clean_text) < MIN_CHARS_PER_PAGE:
            reason = f"only {len(clean_text)} usable chars (min {MIN_CHARS_PER_PAGE}) -- likely JS-rendered or blocked page"
            _log(f"{url} -> skipped ({reason})")
            return None, reason

        clean_text = clean_text[:MAX_CHARS_PER_PAGE]
        _log(f"{url} -> OK ({len(clean_text)} chars)")
        return {"url": url, "title": title, "content": clean_text}, ""

    except requests.exceptions.Timeout:
        reason = f"timed out after {REQUEST_TIMEOUT}s"
        _log(f"{url} -> skipped ({reason})")
        return None, reason
    except requests.exceptions.SSLError as e:
        reason = f"SSL error: {e}"
        _log(f"{url} -> skipped ({reason})")
        return None, reason
    except requests.exceptions.RequestException as e:
        reason = f"request failed: {e}"
        _log(f"{url} -> skipped ({reason})")
        return None, reason
    except Exception as e:
        reason = f"unexpected error: {e}"
        _log(f"{url} -> skipped ({reason})")
        return None, reason


def scrape_many(urls: List[str]) -> Tuple[List[dict], List[str]]:
    """
    Scrape a list of URLs. Returns (docs, diagnostics) where diagnostics is a
    list of "<url>: <reason>" strings for every URL that failed, so the
    pipeline can explain *why* it ended up with no content instead of just
    reporting an empty list.
    """
    docs, diagnostics = [], []
    for url in urls:
        doc, reason = scrape_url(url)
        if doc:
            docs.append(doc)
        else:
            diagnostics.append(f"{url}: {reason}")
    return docs, diagnostics
