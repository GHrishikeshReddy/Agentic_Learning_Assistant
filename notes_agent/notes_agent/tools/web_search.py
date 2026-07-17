"""
Web search tool.

Uses DuckDuckGo via the `ddgs` package (no API key required) to find candidate
pages for a query. `ddgs` is notoriously prone to rate-limiting -- firing
several queries back-to-back very often trips a 202/Ratelimit response and
silently returns nothing if you don't handle it explicitly. This module
specifically detects that case, backs off with jitter, and reports *why*
a query failed instead of just returning an empty list with no explanation.
"""
from typing import List, Tuple
import time
import random

try:
    from ddgs import DDGS
    try:
        from ddgs.exceptions import RatelimitException, DDGSException
    except ImportError:
        RatelimitException = DDGSException = Exception
except ImportError:  # fallback for older installs
    from duckduckgo_search import DDGS
    try:
        from duckduckgo_search.exceptions import RatelimitException, DuckDuckGoSearchException as DDGSException
    except ImportError:
        RatelimitException = DDGSException = Exception

from notes_agent.notes_agent.config import RESULTS_PER_QUERY, BLOCKED_DOMAINS, VERBOSE


def _log(msg: str):
    if VERBOSE:
        print(f"[web_search] {msg}")


def _is_blocked(url: str) -> bool:
    url_lower = url.lower()
    return any(domain in url_lower for domain in BLOCKED_DOMAINS)


def search_web(query: str, max_results: int = RESULTS_PER_QUERY, retries: int = 3) -> Tuple[List[dict], str]:
    """
    Run a single web search query.

    Returns (results, diagnostic) where diagnostic is "" on success or a
    short human-readable reason when results ended up empty, so callers can
    surface *why* rather than just "nothing found".
    """
    last_error = ""
    for attempt in range(retries + 1):
        try:
            results = []
            with DDGS() as ddgs:
                for r in ddgs.text(query, max_results=max_results * 2):  # over-fetch, then filter
                    url = r.get("href") or r.get("url") or ""
                    if not url or _is_blocked(url):
                        continue
                    results.append({
                        "title": r.get("title", "").strip(),
                        "url": url,
                        "snippet": r.get("body", "").strip(),
                    })
                    if len(results) >= max_results:
                        break
            _log(f"query='{query}' -> {len(results)} result(s)")
            return results, ""
        except RatelimitException:
            last_error = "DuckDuckGo rate-limited this request"
            backoff = (2 ** attempt) + random.uniform(0.5, 1.5)  # 1.5s, 2.5-3.5s, 4.5-5.5s...
            _log(f"query='{query}' rate-limited (attempt {attempt + 1}/{retries + 1}), "
                 f"backing off {backoff:.1f}s")
            time.sleep(backoff)
        except DDGSException as e:
            last_error = f"DuckDuckGo search error: {e}"
            _log(f"query='{query}' failed: {e}")
            time.sleep(1.0 + random.uniform(0, 0.5))
        except Exception as e:
            last_error = f"Unexpected search error: {e}"
            _log(f"query='{query}' unexpected error: {e}")
            time.sleep(1.0 + random.uniform(0, 0.5))

    return [], last_error


def search_multiple(queries: List[str], results_per_query: int = RESULTS_PER_QUERY) -> Tuple[List[dict], List[str]]:
    """
    Run several queries sequentially with jitter between them (to avoid
    tripping rate limits in the first place), de-duplicate by URL, and
    collect any per-query diagnostics.

    Returns (aggregated_results, diagnostics) -- diagnostics is a list of
    "<query>: <reason>" strings for queries that returned nothing.
    """
    seen_urls = set()
    aggregated = []
    diagnostics = []

    for i, q in enumerate(queries):
        if i > 0:
            time.sleep(0.8 + random.uniform(0.3, 1.2))  # proactive jitter, not just on retry

        results, error = search_web(q, max_results=results_per_query)
        if not results and error:
            diagnostics.append(f"'{q}': {error}")

        for r in results:
            if r["url"] in seen_urls:
                continue
            seen_urls.add(r["url"])
            aggregated.append(r)

    return aggregated, diagnostics
