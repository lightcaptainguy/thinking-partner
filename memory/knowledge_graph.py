"""
Persistent knowledge graph + semantic memory using nomic-embed-text.

Two things stored on disk across sessions:
  - facts:  extracted persistent facts / entities / connections
  - turns:  past conversation turns, each embedded for semantic retrieval

All embedding done by nomic-embed-text (not the main LLM).
The main LLM (qwen) is only invoked for fact extraction, async in background.
"""
import json
import math
import threading
import requests
from pathlib import Path
from datetime import datetime

from config import EMBED_MODEL, FACT_MODEL, GRAPH_FILE, REMOTE_OLLAMA_URL

_GENERATE_URL = f"{REMOTE_OLLAMA_URL}/api/generate"
_EMBED_URL    = f"{REMOTE_OLLAMA_URL}/api/embeddings"
_EMPTY     = {"facts": [], "entities": {}, "turns": []}


# ── Disk I/O ──────────────────────────────────────────────────────────────────

def _load() -> dict:
    try:
        return json.loads(Path(GRAPH_FILE).read_text(encoding="utf-8"))
    except Exception:
        return {k: v.copy() if isinstance(v, (list, dict)) else v for k, v in _EMPTY.items()}


def _save(g: dict) -> None:
    Path(GRAPH_FILE).parent.mkdir(parents=True, exist_ok=True)
    Path(GRAPH_FILE).write_text(
        json.dumps(g, ensure_ascii=False, indent=2), encoding="utf-8"
    )


# ── Embedding (nomic-embed-text, not qwen) ────────────────────────────────────

def _embed(text: str) -> list[float] | None:
    try:
        r = requests.post(
            _EMBED_URL,
            json={"model": EMBED_MODEL, "prompt": text[:2000]},
            timeout=20,
        )
        r.raise_for_status()
        return r.json()["embedding"]
    except Exception:
        return None


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na  = math.sqrt(sum(x * x for x in a))
    nb  = math.sqrt(sum(x * x for x in b))
    return dot / (na * nb + 1e-9)


# ── Public API ────────────────────────────────────────────────────────────────

def store_turn(user: str, assistant: str) -> None:
    """
    Embed and persist a conversation turn.
    Runs in a background thread — never blocks the agent.
    """
    def _work():
        g   = _load()
        txt = f"User: {user}\nAssistant: {assistant}"
        vec = _embed(txt)
        g["turns"].append({
            "user":      user[:500],
            "assistant": assistant[:700],
            "vec":       vec,
            "ts":        datetime.now().isoformat(),
        })
        # Rolling cap: keep last 300 turns
        if len(g["turns"]) > 300:
            g["turns"] = g["turns"][-300:]
        _save(g)

    threading.Thread(target=_work, daemon=True).start()


def store_fact(content: str, entities: list[str] | None = None) -> None:
    """Add a fact to the graph (deduplicates by content)."""
    g = _load()
    if any(f["content"].lower() == content.lower() for f in g["facts"]):
        return
    vec = _embed(content)
    g["facts"].append({
        "content":  content,
        "entities": entities or [],
        "vec":      vec,
        "ts":       datetime.now().isoformat(),
    })
    for e in (entities or []):
        g["entities"].setdefault(e, {"ts": datetime.now().isoformat(), "facts": []})
        g["entities"][e]["facts"].append(content[:120])
    _save(g)


def get_relevant_context(query: str, top_turns: int = 4, top_facts: int = 5) -> str:
    """
    Embed the query with nomic-embed-text, return the most semantically relevant
    past turns and stored facts as a formatted context string.
    Skips embedding entirely if graph is empty — no speed penalty on first run.
    """
    g = _load()

    has_facts = any(f.get("vec") for f in g.get("facts", []))
    has_turns = any(t.get("vec") for t in g.get("turns", []))
    if not has_facts and not has_turns:
        return ""  # nothing stored yet, skip embed call entirely

    q_vec = _embed(query)
    parts = []

    # ── Relevant facts ────────────────────────────────────────────────
    facts_with_vec = [f for f in g["facts"] if f.get("vec")]
    if facts_with_vec:
        if q_vec:
            ranked = sorted(facts_with_vec, key=lambda f: _cosine(q_vec, f["vec"]), reverse=True)
        else:
            ranked = facts_with_vec[-top_facts:]
        top = ranked[:top_facts]
        if top:
            lines = ["[Memory — facts I know about you / this project]"]
            lines += [f"• {f['content']}" for f in top]
            parts.append("\n".join(lines))

    # ── Semantically relevant past turns ─────────────────────────────
    turns_with_vec = [t for t in g["turns"] if t.get("vec")]
    if turns_with_vec:
        if q_vec:
            ranked_t = sorted(turns_with_vec, key=lambda t: _cosine(q_vec, t["vec"]), reverse=True)
        else:
            ranked_t = turns_with_vec[-top_turns:]
        top_t = ranked_t[:top_turns]
        if top_t:
            lines = ["[Memory — relevant past conversations]"]
            for t in top_t:
                lines.append(f"Q: {t['user'][:150]}")
                lines.append(f"A: {t['assistant'][:250]}")
                lines.append("")
            parts.append("\n".join(lines))

    return "\n\n".join(parts)


def extract_facts_async(user: str, assistant: str) -> None:
    """
    Background thread: use gemma3:1b to extract persistent facts from a turn.
    Completely separate from qwen — no GPU contention.
    """
    def _work():
        prompt = (
            "Extract 0-3 important persistent facts from this conversation exchange. "
            "Only extract things worth remembering long-term: user goals, preferences, "
            "project names/details, people mentioned, decisions made. "
            "Skip trivial or session-only details. "
            "Output each fact as: FACT: <one concise sentence>\n"
            "If nothing is worth keeping, output nothing.\n\n"
            f"User: {user[:400]}\n"
            f"Assistant: {assistant[:400]}"
        )
        try:
            resp = requests.post(
                _GENERATE_URL,
                json={"model": FACT_MODEL, "prompt": prompt, "stream": False},
                timeout=30,
            )
            resp.raise_for_status()
            raw = resp.json().get("response", "")
            for line in raw.splitlines():
                line = line.strip()
                if line.upper().startswith("FACT:"):
                    fact = line[5:].strip()
                    if len(fact) > 10:
                        store_fact(fact)
        except Exception:
            pass

    threading.Thread(target=_work, daemon=True).start()
