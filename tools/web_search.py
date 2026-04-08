from duckduckgo_search import DDGS


def web_search(query: str, max_results: int = 5) -> str:
    """
    Search the web. Returns title, snippet, and URL for each result.
    Use fetch_page(url) to read the full content of any result.
    """
    try:
        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                title = r.get("title", "")
                body  = r.get("body", "")
                href  = r.get("href", "")
                results.append(f"**{title}**\n{body}\nURL: {href}")
        return "\n\n".join(results) if results else "No results found."
    except Exception as e:
        return f"[search error] {e}"
