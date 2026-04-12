"""
obsidian_cli.py — Obsidian CLI wrapper (CLI-primary, REST fallback for list/search only)

Uses the official Obsidian CLI (v1.12+). Enable in Obsidian → Settings → General → CLI.
All commands use subprocess with list args (no shell quoting needed).
"""
import os
import re
import subprocess
import logging
from typing import Optional, List, Tuple

import requests

from config import VAULT_PATH, OBSIDIAN_PORT, OBSIDIAN_API_KEY

logging.basicConfig(level=logging.WARNING, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("ObsidianManager")

BASE_URL   = f"http://127.0.0.1:{OBSIDIAN_PORT}"
HEADERS    = {"Authorization": f"Bearer {OBSIDIAN_API_KEY}"}
MD_HEADERS = {**HEADERS, "Content-Type": "text/markdown"}


class ObsidianManager:
    """
    Obsidian vault operations via the official CLI (v1.12+).
    Falls back to REST API only for operations the CLI doesn't support well (list, search).
    """

    def __init__(self, vault_path: Optional[str] = None):
        self.vault_path = (vault_path or VAULT_PATH).rstrip(os.sep)
        self._cli_available: Optional[bool] = None
        self._rest_available: Optional[bool] = None

    # ── CLI availability ─────────────────────────────────────────────────────────

    @property
    def cli_available(self) -> bool:
        if self._cli_available is None:
            try:
                r = subprocess.run(["obsidian", "--version"], capture_output=True, text=True, timeout=5)
                self._cli_available = r.returncode == 0
            except FileNotFoundError:
                self._cli_available = False
            except Exception:
                self._cli_available = False
        return self._cli_available

    @property
    def rest_available(self) -> bool:
        if self._rest_available is None:
            try:
                r = requests.get(f"{BASE_URL}/vault/", headers=HEADERS, timeout=5)
                self._rest_available = r.status_code == 200
            except Exception:
                self._rest_available = False
        return self._rest_available

    # ── Core subprocess runner ───────────────────────────────────────────────────

    def _cli(self, *args: str, timeout: int = 30) -> Optional[str]:
        """Run `obsidian <args>` and return stdout, or None on failure."""
        cmd = ["obsidian"] + list(args)
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
            if r.returncode == 0:
                return r.stdout.strip() or ""
            logger.warning(f"CLI non-zero ({r.returncode}): {r.stderr[:120]}")
            return None
        except FileNotFoundError:
            logger.warning("obsidian not in PATH")
            return None
        except subprocess.TimeoutExpired:
            logger.warning(f"CLI timeout: {' '.join(cmd)}")
            return None
        except Exception as e:
            logger.warning(f"CLI error: {e}")
            return None

    def _norm(self, filename: str) -> str:
        """Strip slashes, ensure .md extension."""
        f = filename.strip().strip("/")
        if not f.endswith(".md"):
            f += ".md"
        return f

    def _content_safe(self, content: str) -> str:
        """Escape newlines for CLI content arg."""
        return content.replace("\n", "\\n").replace('"', '\\"')

    # ── Note CRUD ────────────────────────────────────────────────────────────────

    def read(self, filename: str) -> str:
        """Read a note by name or path."""
        out = self._cli("read", f"file={filename}")
        if out is not None:
            return out if out else f"[Note is empty: {filename}]"
        return f"[read error] CLI failed for: {filename}"

    def write(self, filename: str, content: str) -> str:
        """Create or overwrite a note."""
        filename = self._norm(filename)
        out = self._cli("create", f"name={filename}", f"content={self._content_safe(content)}", "silent", "overwrite")
        if out is not None:
            return f"[OK] created/overwrote: {filename}"
        return f"[write error] CLI failed for: {filename}"

    def append(self, filename: str, content: str) -> str:
        """Append content to a note."""
        filename = self._norm(filename)
        out = self._cli("append", f"file={filename}", f"content={self._content_safe(content)}")
        if out is not None:
            return f"[OK] appended to: {filename}"
        return f"[append error] CLI failed for: {filename}"

    def edit(self, filename: str, find_text: str, replace_text: str) -> str:
        """Find and replace text in a note (read → replace → write)."""
        filename = self._norm(filename)
        current = self.read(filename)
        if current.startswith("["):
            return current
        if find_text not in current:
            return f"[edit error] text not found in {filename}"
        updated = current.replace(find_text, replace_text, 1)
        return self.write(filename, updated)

    def delete(self, filename: str) -> str:
        """Delete a note."""
        filename = self._norm(filename)
        out = self._cli("delete", f"file={filename}")
        if out is not None:
            return f"[OK] deleted: {filename}"
        return f"[delete error] CLI failed for: {filename}"

    def move(self, filename: str, dest: str) -> str:
        """Move/rename a note."""
        filename = self._norm(filename)
        dest = self._norm(dest)
        out = self._cli("move", f"file={filename}", f"destination={dest}")
        if out is not None:
            return f"[OK] moved {filename} → {dest}"
        return f"[move error] CLI failed"

    def open_note(self, filename: str) -> str:
        """Open a note in the Obsidian UI."""
        out = self._cli("open", f"file={filename}")
        return f"[OK] opened: {filename}" if out is not None else f"[open error] CLI failed"

    # ── Daily notes ──────────────────────────────────────────────────────────────

    def daily_read(self) -> str:
        """Read today's daily note."""
        out = self._cli("daily:read")
        return out if out is not None else "[daily:read error] CLI failed"

    def daily_append(self, content: str) -> str:
        """Append content to today's daily note."""
        out = self._cli("daily:append", f"content={self._content_safe(content)}")
        if out is not None:
            return "[OK] appended to daily note"
        return "[daily:append error] CLI failed"

    def daily_open(self) -> str:
        """Open today's daily note in the UI."""
        out = self._cli("daily")
        return "[OK] opened daily note" if out is not None else "[daily error] CLI failed"

    # ── Search & discovery ───────────────────────────────────────────────────────

    def search(self, query: str, limit: int = 10) -> str:
        """Search the vault."""
        out = self._cli("search", f"query={query}", f"limit={limit}")
        if out is not None:
            return out if out else "No results found."
        # REST fallback
        try:
            r = requests.post(
                f"{BASE_URL}/search/simple/",
                params={"query": query, "contextLength": 400},
                headers=HEADERS, timeout=15,
            )
            r.raise_for_status()
            results = r.json()
            if not results:
                return "No matching notes found."
            parts = []
            for res in results[:limit]:
                fname = res.get("filename", "unknown")
                snippets = [m.get("context", "").strip() for m in res.get("matches", [])[:3] if m.get("context")]
                parts.append(f"[{fname}]\n" + "\n".join(snippets))
            return "\n\n---\n".join(parts) if parts else "No matching notes found."
        except Exception as e:
            return f"[search error] {e}"

    def backlinks(self, filename: str) -> str:
        """Find all notes that link to this note."""
        out = self._cli("backlinks", f"file={filename}")
        if out is not None:
            return out if out else f"No backlinks found for: {filename}"
        return f"[backlinks error] CLI failed for: {filename}"

    def tags(self, sort_by: str = "count") -> str:
        """List all tags in the vault with counts."""
        out = self._cli("tags", f"sort={sort_by}", "counts")
        return out if out is not None else "[tags error] CLI failed"

    def list_files(self, filter_kw: str = "") -> List[str]:
        """List all notes in the vault."""
        out = self._cli("files")
        if out is not None:
            lines = [l.strip() for l in out.split("\n") if l.strip()]
            if filter_kw:
                lines = [l for l in lines if filter_kw.lower() in l.lower()]
            return sorted(lines)
        # REST fallback
        try:
            r = requests.get(f"{BASE_URL}/vault/", headers=HEADERS, timeout=10)
            r.raise_for_status()
            files = r.json().get("files", [])
            md = [f for f in files if f.endswith(".md") or f.endswith(".canvas")]
            if filter_kw:
                md = [f for f in md if filter_kw.lower() in f.lower()]
            return sorted(md)
        except Exception:
            return []

    # ── Tasks ────────────────────────────────────────────────────────────────────

    def tasks(self, source: str = "daily", filter_: str = "todo") -> str:
        """List tasks. source: daily|vault. filter_: todo|done|all"""
        out = self._cli("tasks", source, filter_)
        return out if out is not None else "[tasks error] CLI failed"

    def tasks_all(self) -> str:
        """List all incomplete tasks across the vault."""
        out = self._cli("tasks", "vault", "todo")
        return out if out is not None else "[tasks error] CLI failed"

    # ── Properties (frontmatter) ─────────────────────────────────────────────────

    def property_get(self, name: str, filename: str) -> str:
        """Get a frontmatter property value."""
        out = self._cli("property:get", f"name={name}", f"file={filename}")
        return out if out is not None else f"[property:get error] CLI failed"

    def property_set(self, name: str, value: str, filename: str) -> str:
        """Set a frontmatter property."""
        out = self._cli("property:set", f"name={name}", f"value={value}", f"file={filename}")
        if out is not None:
            return f"[OK] set {name}={value} in {filename}"
        return f"[property:set error] CLI failed"

    def property_remove(self, name: str, filename: str) -> str:
        """Remove a frontmatter property."""
        out = self._cli("property:remove", f"name={name}", f"file={filename}")
        if out is not None:
            return f"[OK] removed property {name} from {filename}"
        return f"[property:remove error] CLI failed"

    # ── Templates ────────────────────────────────────────────────────────────────

    def new_from_template(self, template: str, name: str) -> str:
        """Create a new note from a template."""
        out = self._cli("create", f"template={template}", f"name={name}", "silent")
        if out is not None:
            return f"[OK] created {name} from template {template}"
        return f"[template error] CLI failed"

    # ── Vault info ───────────────────────────────────────────────────────────────

    def get_vault_stats(self) -> dict:
        files = self.list_files()
        return {
            "notes": len(files),
            "cli":   self.cli_available,
            "rest":  self.rest_available,
        }

    def check_status(self) -> dict:
        return {
            "cli_available":  self.cli_available,
            "rest_available": self.rest_available,
            "vault_path":     self.vault_path,
        }

    # ── Aliases for __init__.py compatibility ────────────────────────────────────

    def create(self, filename: str, content: str) -> str:
        return self.write(filename, content)

    def list_notes(self, filter_kw: str = "") -> List[str]:
        return self.list_files(filter_kw)

    def search_vault(self, query: str, context_length: int = 400) -> Tuple[str, List[str]]:
        results = self.search(query)
        found = re.findall(r'\[([^\]]+\.md)\]', results)
        return results, found
