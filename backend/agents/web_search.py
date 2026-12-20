import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
from dotenv import load_dotenv
from tavily import TavilyClient

logger = logging.getLogger(__name__)

# Load environment variables from backend/.env
env_path = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(env_path)

# Connect to Tavily (kept optional at import time for safe startup/testing)
_api_key = os.getenv("TAVILY_API_KEY")
client = TavilyClient(api_key=_api_key) if _api_key else None


class TavilySearchError(Exception):
    """Raised when Tavily web search fails or cannot be executed."""


def _get_tavily_client() -> TavilyClient:
    global client
    if client is not None:
        return client
    api_key = (os.getenv("TAVILY_API_KEY") or "").strip()
    if not api_key:
        raise TavilySearchError("Tavily API key is not configured.")
    client = TavilyClient(api_key=api_key)
    return client


def _extract_domain(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    try:
        netloc = urlparse(url).netloc.lower()
        return netloc[4:] if netloc.startswith("www.") else netloc
    except Exception:
        return None


def classify_source_credibility(url: Optional[str]) -> str:
    """Classify source domain into credibility tiers to guide evidence weighting."""
    domain = _extract_domain(url) or ""
    if not domain:
        return "web_source"

    gov_markers = (
        ".gov", ".gov.", ".mil", "europa.eu", "who.int", "un.org", "oecd.org",
        "worldbank.org", "imf.org", "census.gov", "bls.gov", "sba.gov",
        "rbi.org.in", "data.gov", "nces.ed.gov", "statcan.gc.ca", "ons.gov.uk",
    )
    if any(m in domain for m in gov_markers):
        return "government_official"

    academic_markers = (".edu", ".ac.", "arxiv.org", "pubmed", "ncbi.nlm.nih.gov", "sciencedirect.com", "springer.com", "ieee.org", "acm.org", "nature.com", "jstor.org", "ssrn.com")
    if any(m in domain for m in academic_markers):
        return "academic"

    research_markers = (
        "statista.com", "pewresearch.org", "mckinsey.com", "gartner.com",
        "forrester.com", "deloitte.com", "pwc.com", "bcg.com", "kpmg.com",
        "ey.com", "accenture.com", "grandviewresearch.com", "marketsandmarkets.com",
        "ibisworld.com", "cbinsights.com", "pitchbook.com", "idc.com", "nielsen.com",
        "weforum.org", "nasscom.in", "ibef.org", "fortunebusinessinsights.com",
        "mordorintelligence.com", "precedenceresearch.com", "imarcgroup.com",
        "alliedmarketresearch.com", "verifiedmarketresearch.com",
    )
    if any(m in domain for m in research_markers):
        return "research_org"

    business_markers = (
        "reuters.com", "bloomberg.com", "ft.com", "wsj.com", "economist.com",
        "hbr.org", "forbes.com", "techcrunch.com", "cnbc.com", "bbc.com",
        "nytimes.com", "businessinsider.com", "inc.com", "fastcompany.com",
        "economictimes.indiatimes.com", "livemint.com",
    )
    if any(m in domain for m in business_markers):
        return "business_publication"

    if domain.endswith(".org"):
        return "industry_association"

    return "web_source"


def normalize_tavily_item(item: Dict[str, Any], query: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Normalize a single Tavily search result while preserving metadata."""
    url = (item.get("url") or "").strip()
    title = (item.get("title") or "").strip()
    content = (item.get("content") or item.get("snippet") or "").strip()

    if not url or not content:
        return None

    source = item.get("source") or _extract_domain(url) or "Unknown source"
    published_date = item.get("published_date") or item.get("publishedDate") or None

    return {
        "title": title or source,
        "url": url,
        "content": content,
        "source": source,
        "published_date": published_date,
        "query": query or item.get("query"),
        "credibility_tier": item.get("credibility_tier") or classify_source_credibility(url),
    }


def deduplicate_sources(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Deduplicate normalized sources by canonical URL while preserving highest-credibility items first."""
    tier_rank = {
        "government_official": 0,
        "research_org": 1,
        "academic": 2,
        "industry_association": 3,
        "business_publication": 4,
        "web_source": 5,
    }
    seen_urls = set()
    normalized: List[Dict[str, Any]] = []

    for item in results:
        norm = normalize_tavily_item(item) if isinstance(item, dict) else None
        if not norm:
            continue
        canonical_url = norm["url"].rstrip("/")
        if canonical_url in seen_urls:
            continue
        seen_urls.add(canonical_url)
        normalized.append(norm)

    normalized.sort(key=lambda r: tier_rank.get(r.get("credibility_tier") or "web_source", 5))
    return normalized


def search_web_detailed(
    query: str,
    max_results: int = 5,
    search_depth: str = "advanced",
    timeout: float = 30.0,
) -> List[Dict[str, Any]]:
    """
    Execute a Tavily search and return normalized results with metadata.
    Raises TavilySearchError on failure rather than returning an empty list.
    """
    if not query or not query.strip():
        return []

    tavily_client = _get_tavily_client()

    try:
        response = tavily_client.search(
            query=query.strip(),
            search_depth=search_depth,
            max_results=max_results,
            timeout=timeout,
        )
    except Exception as exc:
        logger.warning("Tavily search failed for query (%s): %s", type(exc).__name__, str(exc)[:200])
        raise TavilySearchError(f"Tavily search request failed: {type(exc).__name__}") from exc

    raw_results = response.get("results", []) if isinstance(response, dict) else []
    normalized: List[Dict[str, Any]] = []
    for item in raw_results:
        norm = normalize_tavily_item(item, query=query.strip())
        if norm:
            normalized.append(norm)
    return normalized


def search_web(query):
    """Existing Milestone 1 search interface preserved for backward compatibility."""
    try:
        tavily_client = _get_tavily_client()
        response = tavily_client.search(
            query=query,
            search_depth="basic",
            max_results=5,
        )

        results = []

        for item in response.get("results", []):
            results.append({
                "title": item.get("title"),
                "url": item.get("url"),
                "content": item.get("content"),
                "source": _extract_domain(item.get("url")),
                "published_date": item.get("published_date") or item.get("publishedDate"),
            })

        return results

    except Exception as e:
        print("Tavily Search Error:", type(e).__name__)
        return []