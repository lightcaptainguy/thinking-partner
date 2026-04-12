"""
Semantic search over the Obsidian vault using nomic-embed-text via Ollama.
Embeddings are cached to disk and only recomputed when note content changes.
"""
import json
import hashlib
import requests
import math
from pathlib import Path

from tools.obsidian import list_notes, read_note
from config import EMBED_MODEL, EMBED_CACHE_FILE, EMBED_TOP_K, REMOTE_OLLAMA_URL

OLLAMA_EMBED_URL = f"{REMOTE_OLLAMA_URL}/api/embeddings"


def _embed(text: str) -> list[float]:
    resp = requests.post(
        OLLAMA_EMBED_URL,
        json={"model": EMBED_MODEL, "prompt": text},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["embedding"]


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na  = math.sqrt(sum(x * x for x in a))
    nb  = math.sqrt(sum(x * x for x in b))
    return dot / (na * nb + 1e-9)


def _load_cache() -> dict:
    try:
        return json.loads(Path(EMBED_CACHE_FILE).read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_cache(cache: dict) -> None:
    Path(EMBED_CACHE_FILE).write_text(
        json.dumps(cache, ensure_ascii=False), encoding="utf-8"
    )


def _md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def update_index(max_notes: int = 500) -> str:
    """Re-embed any notes whose content has changed. Returns a status string."""
    notes = list_notes()[:max_notes]
    cache = _load_cache()
    new_count = 0

    for path in notes:
        if not path.endswith(".md"):
            continue
        content = read_note(path)
        if not content or content.startswith("["):
            continue
        h = _md5(content)
        if cache.get(path, {}).get("hash") == h:
            continue  # unchanged
        try:
            vec = _embed(content[:3000])
        except Exception as e:
            continue  # skip if Ollama unreachable
        cache[path] = {
            "hash":    h,
            "vec":     vec,
            "snippet": content[:400],
        }
        new_count += 1

    _save_cache(cache)
    return f"[OK] index updated — {new_count} notes re-embedded, {len(cache)} total"


def _reindex_background() -> None:
    """Re-embed changed notes in a background thread — never blocks search."""
    import threading
    def _work():
        try:
            notes  = list_notes()
            cache  = _load_cache()
            changed = False
            for path in notes:
                if not path.endswith(".md"):
                    continue
                content = read_note(path)
                if not content or content.startswith("["):
                    continue
                h = _md5(content)
                if cache.get(path, {}).get("hash") == h:
                    continue
                vec = _embed(content[:3000])
                if vec:
                    cache[path] = {"hash": h, "vec": vec, "snippet": content[:400]}
                    changed = True
            if changed:
                _save_cache(cache)
        except Exception:
            pass
    threading.Thread(target=_work, daemon=True).start()


def semantic_search(query: str, top_k: int = EMBED_TOP_K) -> str:
    """
    Embed the query with nomic-embed-text and return the top-k most similar vault notes.
    Re-indexing of changed notes happens in the background — search is never blocked.
    """
    cache = _load_cache()

    # Always kick off background re-index (non-blocking, no-op if nothing changed)
    _reindex_background()

    if not cache:
        return "Vault index is being built in the background — try semantic search again shortly."

    try:
        q_vec = _embed(query)
    except Exception as e:
        return f"[semantic_search error] Could not embed query: {e}"

    scored = [
        (path, _cosine(q_vec, data["vec"]), data["snippet"])
        for path, data in cache.items()
        if "vec" in data
    ]
    scored.sort(key=lambda x: x[1], reverse=True)

    results = []
    for path, score, snippet in scored[:top_k]:
        results.append(f"[score {score:.2f}] {path}\n{snippet[:300]}")

    return "\n\n---\n".join(results) if results else "No relevant notes found."
