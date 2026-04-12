"""
tools.py — Tool wrappers for Thinking Partner

This module exports all Obsidian tools for use by agent.py.
The new obsidian_cli.py provides CLI-first + REST fallback.

Usage in agent.py:
    from tools import (
        read_note, write_note, append_note, edit_note,
        list_notes, search_vault, get_vault_stats, check_status
    )
"""

from tools.obsidian_cli import (
    ObsidianManager,
    read, write, append, edit,
    list_notes as list_notes_cli,
    search, create, delete,
    get_vault_stats, check_status,
)
from tools.obsidian import (
    search_vault as search_vault_rest,
    read_note as read_note_rest,
    write_note as write_note_rest,
    append_note as append_note_rest,
    edit_note as edit_note_rest,
    list_notes as list_notes_rest,
)

# Create default manager (auto-configured from config.py)
_manager = ObsidianManager()

# Wrapper functions that use the manager
def read_note(filename: str) -> str:
    """Read a note (uses CLI + REST fallback)."""
    return _manager.read(filename)


def write_note(filename: str, content: str) -> str:
    """Create/overwrite a note (uses CLI + REST fallback)."""
    return _manager.write(filename, content)


def append_note(filename: str, content: str) -> str:
    """Append to a note (uses CLI + REST fallback)."""
    return _manager.append(filename, content)


def edit_note(filename: str, find_text: str, replace_text: str) -> str:
    """Edit a note (uses CLI + REST fallback)."""
    return _manager.edit(filename, find_text, replace_text)


def list_notes(filter_kw: str = "") -> list:
    """List notes in vault (uses CLI + REST fallback)."""
    return _manager.list_files(filter_kw)


def search_vault(query: str, context_length: int = 400) -> tuple:
    """Search vault and return (results, filenames)."""
    results = _manager.search(query)
    filenames = _manager.list_files()
    return results, filenames


def get_vault_stats() -> dict:
    """Get vault statistics."""
    return _manager.get_vault_stats()


def check_status() -> dict:
    """Check CLI and REST availability."""
    return _manager.check_status()


# Export all tools for import convenience
__all__ = [
    # Core operations
    "read_note", "write_note", "append_note", "edit_note",
    "list_notes", "search_vault", "create", "delete",
    # Stats
    "get_vault_stats", "check_status",
    # Manager
    "ObsidianManager",
    # Legacy (backward compatibility)
    "search_vault_rest", "read_note_rest", "write_note_rest",
    "append_note_rest", "edit_note_rest", "list_notes_rest",
]