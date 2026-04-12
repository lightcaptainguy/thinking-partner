"""
Obsidian Tools Package

This package provides unified access to Obsidian vault operations via:
1. **Obsidian CLI** (primary) - Fast, offline, no plugin required
2. **REST API** (fallback) - Works with Local REST API plugin

All tools automatically try CLI first, then fall back to REST if CLI is unavailable.

Usage:
    from tools.obsidian_cli import ObsidianManager

    # Auto-configured from config.py
    manager = ObsidianManager()

    # Read a note
    content = manager.read("Daily/2026-04-12.md")

    # Search
    results = manager.search("python")
"""

# Create default manager first (this is lazy - won't error on import)
try:
    from tools.obsidian_cli import ObsidianManager
    _manager = ObsidianManager()
    manager_available = True
except Exception:
    _manager = None
    manager_available = False

# Core functions - use manager if available, otherwise legacy
def read_note(filename: str) -> str:
    if _manager:
        return _manager.read(filename)
    # Fallback to legacy
    from tools.obsidian import read_note as legacy_read
    return legacy_read(filename)


def write_note(filename: str, content: str) -> str:
    if _manager:
        return _manager.write(filename, content)
    from tools.obsidian import write_note as legacy_write
    return legacy_write(filename, content)


def append_note(filename: str, content: str) -> str:
    if _manager:
        return _manager.append(filename, content)
    from tools.obsidian import append_note as legacy_append
    return legacy_append(filename, content)


def edit_note(filename: str, find_text: str, replace_text: str) -> str:
    if _manager:
        return _manager.edit(filename, find_text, replace_text)
    from tools.obsidian import edit_note as legacy_edit
    return legacy_edit(filename, find_text, replace_text)


def list_notes(filter_kw: str = "") -> list:
    if _manager:
        return _manager.list_files(filter_kw)
    from tools.obsidian import list_notes as legacy_list
    return legacy_list(filter_kw)


def search_vault(query: str, context_length: int = 400):
    if _manager:
        results = _manager.search(query)
        filenames = _manager.list_files()
        return results, filenames
    from tools.obsidian import search_vault as legacy_search
    return legacy_search(query, context_length)


def get_vault_stats():
    if _manager:
        return _manager.get_vault_stats()
    from tools.obsidian import vault_stats as legacy_stats
    return legacy_stats()


def check_status():
    if _manager:
        return _manager.check_status()
    return {"cli": False, "rest": True, "vault_path": VAULT_PATH}


# Also export manager for advanced usage
ObsidianManager = ObsidianManager


# Legacy imports (kept for backward compatibility)
from tools.obsidian import search_vault as obsidian_search_vault
from tools.obsidian import read_note as obsidian_read_note
from tools.obsidian import write_note as obsidian_write_note
from tools.obsidian import append_note as obsidian_append_note
from tools.obsidian import edit_note as obsidian_edit_note
from tools.obsidian import list_notes as obsidian_list_notes

__all__ = [
    # Main manager
    "ObsidianManager",
    # Core operations
    "read_note", "write_note", "append_note", "edit_note",
    "list_notes", "search_vault", "get_vault_stats", "check_status",
    # Legacy tools (for backward compatibility)
    "obsidian_search_vault", "obsidian_read_note", "obsidian_write_note",
    "obsidian_append_note", "obsidian_edit_note", "obsidian_list_notes",
]
