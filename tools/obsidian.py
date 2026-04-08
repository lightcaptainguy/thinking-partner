import requests
from config import OBSIDIAN_API_KEY, OBSIDIAN_PORT

BASE    = f"http://127.0.0.1:{OBSIDIAN_PORT}"
HEADERS = {"Authorization": f"Bearer {OBSIDIAN_API_KEY}"}
MD_HEADERS = {**HEADERS, "Content-Type": "text/markdown"}


def search_vault(query: str, context_length: int = 400) -> tuple[str, list[str]]:
    """Full-text search. Returns (formatted_context, list_of_filenames)."""
    try:
        resp = requests.post(
            f"{BASE}/search/simple/",
            params={"query": query, "contextLength": context_length},
            headers=HEADERS,
            timeout=15,
        )
        resp.raise_for_status()
        results = resp.json()
        if not results:
            return "No matching notes found.", []
        sources, parts = [], []
        for r in results[:5]:
            filename = r.get("filename", "unknown")
            if filename not in sources:
                sources.append(filename)
            snippets = [m.get("context", "").strip() for m in r.get("matches", [])[:3] if m.get("context")]
            parts.append(f"[{filename}]\n" + "\n".join(snippets))
        return "\n\n---\n".join(parts), sources
    except Exception as e:
        return f"[search_vault error] {e}", []


def read_note(filename: str) -> str:
    """Read full content of a note."""
    try:
        resp = requests.get(f"{BASE}/vault/{filename}", headers=HEADERS, timeout=10)
        if resp.status_code == 404:
            return f"Note not found: {filename}"
        resp.raise_for_status()
        return resp.text
    except Exception as e:
        return f"[read_note error] {e}"


def write_note(filename: str, content: str) -> str:
    """Create a new note or completely overwrite an existing one."""
    try:
        # Ensure it's a file not a folder path
        filename = filename.strip().strip("/")
        if not filename.endswith(".md"):
            filename += ".md"

        resp = requests.put(
            f"{BASE}/vault/{filename}",
            headers=MD_HEADERS,
            data=content.encode("utf-8"),
            timeout=10,
        )
        resp.raise_for_status()
        return f"[OK] created/overwrote: {filename}"
    except Exception as e:
        return f"[write_note error] {e}"


def append_note(filename: str, content: str) -> str:
    """Append content to the end of an existing note (creates it if missing)."""
    filename = filename.strip().strip("/")
    if not filename.endswith(".md"):
        filename += ".md"
    try:
        resp = requests.post(
            f"{BASE}/vault/{filename}",
            headers=MD_HEADERS,
            data=content.encode("utf-8"),
            timeout=10,
        )
        resp.raise_for_status()
        return f"[OK] appended to: {filename}"
    except Exception as e:
        return f"[append_note error] {e}"


def edit_note(filename: str, old_text: str, new_text: str) -> str:
    """
    Find and replace a specific section inside an existing note.
    Reads the note, replaces the first occurrence of old_text with new_text, writes back.
    INPUT format: FILENAME: path.md\\nFIND: exact text to find\\nREPLACE: replacement text
    """
    try:
        current = read_note(filename)
        if current.startswith("[read_note error]") or current.startswith("Note not found"):
            return current
        if old_text not in current:
            return f"[edit_note error] text not found in {filename}:\n  '{old_text[:80]}'"
        updated = current.replace(old_text, new_text, 1)
        return write_note(filename, updated)
    except Exception as e:
        return f"[edit_note error] {e}"


def list_notes(filter_kw: str = "") -> list[str]:
    """List all .md and .canvas files, optionally filtered by keyword."""
    try:
        resp = requests.get(f"{BASE}/vault/", headers=HEADERS, timeout=10)
        resp.raise_for_status()
        files = resp.json().get("files", [])
        md = [f for f in files if f.endswith(".md") or f.endswith(".canvas")]
        if filter_kw:
            md = [f for f in md if filter_kw.lower() in f.lower()]
        return sorted(md)
    except Exception:
        return []


def vault_stats() -> dict:
    notes = list_notes()
    return {"notes": len(notes)}
