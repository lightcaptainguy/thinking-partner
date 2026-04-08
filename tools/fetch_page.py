"""
Robust web page fetcher using trafilatura for content extraction.
Strips boilerplate, ads, nav, footers — returns clean article/page text.
Falls back to basic HTML parsing if trafilatura finds nothing.
"""
import re
import requests
from html.parser import HTMLParser

try:
    import trafilatura
    _HAS_TRAFILATURA = True
except ImportError:
    _HAS_TRAFILATURA = False

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept":          "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "DNT":             "1",
}


# ── Fallback parser (no deps) ─────────────────────────────────────────────────

class _Extractor(HTMLParser):
    _SKIP_TAGS = {"script", "style", "nav", "footer", "header", "aside", "noscript"}

    def __init__(self):
        super().__init__()
        self.chunks   = []
        self._depth   = {}  # tag → nesting depth for correct skip tracking

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP_TAGS:
            self._depth[tag] = self._depth.get(tag, 0) + 1

    def handle_endtag(self, tag):
        if tag in self._SKIP_TAGS and self._depth.get(tag, 0) > 0:
            self._depth[tag] -= 1

    def _skipping(self) -> bool:
        return any(v > 0 for v in self._depth.values())

    def handle_data(self, data):
        if not self._skipping():
            text = data.strip()
            if text:
                self.chunks.append(text)


def _basic_extract(html: str) -> str:
    parser = _Extractor()
    parser.feed(html)
    text = "\n".join(parser.chunks)
    # Collapse runs of blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ── Public API ────────────────────────────────────────────────────────────────

def fetch_page(url: str, max_chars: int = 12000) -> str:
    """
    Fetch a URL and return its readable text content.
    Uses trafilatura for clean main-content extraction with fallback to basic HTML strip.
    """
    try:
        resp = requests.get(
            url,
            headers=_HEADERS,
            timeout=20,
            allow_redirects=True,
        )
        resp.raise_for_status()

        html = resp.text

        # ── Primary: trafilatura ──────────────────────────────────
        if _HAS_TRAFILATURA:
            text = trafilatura.extract(
                html,
                include_links=False,
                include_images=False,
                include_tables=True,
                no_fallback=False,
                favor_precision=False,
            )
            if text and len(text.strip()) > 200:
                text = text.strip()
                if len(text) > max_chars:
                    text = text[:max_chars] + "\n...[truncated]"
                return text

        # ── Fallback: basic tag stripper ──────────────────────────
        text = _basic_extract(html)
        if len(text) > max_chars:
            text = text[:max_chars] + "\n...[truncated]"
        return text if text else "[fetch_page] Page returned no readable content."

    except requests.HTTPError as e:
        return f"[fetch_page error] HTTP {e.response.status_code} — {url}"
    except Exception as e:
        return f"[fetch_page error] {e}"
