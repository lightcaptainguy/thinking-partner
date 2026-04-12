# Obsidian CLI Integration

> This document was authored autonomously by the thinking partner system itself — Claude Code + qwen3.5:9b calling the MCP server (gemma4:e2b + gemma4:26B pipeline) overnight. The models designed the architecture, wrote the code, reviewed it, and documented it without human intervention.

This package integrates with Obsidian using two methods simultaneously:
1. **Obsidian CLI** (primary, fast, offline)
2. **REST API** (fallback, requires Local REST API plugin)

## Architecture

The implementation follows a **"Try CLI, Fallback to REST"** pattern:

```
User Request
    │
    ▼
┌─────────────────────────────────┐
│   Try Obsidian CLI (subprocess) │ ◄─── Fast, no plugin needed
└─────────────────────────────────┘
    │
    ├─ Success ────► Return result
    │
    └─ Failed ─────► Fall back to REST API ────► Return result
                           │
                           └─ Failed ─────► Return error
```

## Installation

No additional installation needed! The `obsidian_cli.py` module:
1. Uses your existing `tools/obsidian_tools.py` subprocess pattern
2. Adds REST API fallback automatically
3. Works with or without the Local REST API plugin

### Optional: Install aiobsidian (alternative)

If the CLI approach doesn't work, you can manually install aiobsidian:

```bash
# Requires Python 3.13+
pip install aiobsidian
pip install aiobsidian[rest]  # Optional: for REST API support
```

Then update `config.py` to use aiobsidian instead.

## Usage

### Basic Usage

```python
from tools.obsidian_cli import ObsidianManager

# Create manager (auto-configured from config.py)
manager = ObsidianManager()

# Read a note
content = manager.read("Daily/2026-04-12.md")
print(content)

# Search the vault
results = manager.search("python")
print(results)

# Create a new note
manager.create("Projects/todo.md", "# My Todo\n\n- [ ] Task 1")

# Append to a note
manager.append("Daily/2026-04-12.md", "\n\n- [ ] New task")

# Edit a note
manager.edit("Daily/2026-04-12.md", "Task 1", "Renamed Task")

# List all notes
notes = manager.list_notes()
print(notes)

# Get vault statistics
stats = manager.get_vault_stats()
print(stats)
```

### Status Check

Check if CLI and/or REST are available:

```python
status = manager.check_status()
print(f"CLI available: {status['cli_available']}")
print(f"REST available: {status['rest_available']}")
print(f"Vault path: {status['vault_path']}")
```

### Using with Agent (Thinking Partner)

The tools are automatically used by the agent. Available actions:

```
read_note      INPUT: filename.md or note name
write_note     INPUT: FILENAME: name.md\nCONTENT: text
append_note    INPUT: FILENAME: name.md\nCONTENT: text
edit_note      INPUT: FILENAME: name.md\nFIND: old text\nREPLACE: new text
list_notes     INPUT: optional filter keyword
daily_read     INPUT: (none) — read today's daily note
daily_append   INPUT: content to append to today's daily note
backlinks      INPUT: note name — find all notes linking to it
tags           INPUT: (none) — list all vault tags with counts
tasks          INPUT: (none) — list all incomplete tasks in vault
property_set   INPUT: FILE: name.md\nNAME: key\nVALUE: value
move_note      INPUT: FROM: old.md\nTO: new.md
delete_note    INPUT: filename.md
vault_stats    INPUT: (none) — returns vault statistics
check_status   INPUT: (none) — checks CLI/REST availability
```

## Available Methods

### Core Operations

| Method | Description | CLI Command | REST Endpoint |
|--------|-------------|--------------|----------------|
| `read(filename)` | Read note content | `obsidian read <file>` | `GET /vault/<file>` |
| `write(filename, content)` | Create/overwrite note | `obsidian create <file>` | `PUT /vault/<file>` |
| `append(filename, content)` | Append to note | `obsidian open --append` | `POST /vault/<file>` |
| `edit(filename, find, replace)` | Find & replace | `edit` (custom) | Read + Write |
| `list_notes(filter)` | List notes | `obsidian open --list` | `GET /vault/` |
| `search(query)` | Search vault | `obsidian search <query>` | `POST /search/simple/` |
| `create(filename, content)` | Create new note | Same as write | Same as write |
| `delete(filename)` | Delete note | `obsidian delete --delete-untracked` | `DELETE /vault/<file>` |
| `move(filename, dest)` | Move note | `obsidian move --to <dest>` | Custom |

### Utility Methods

| Method | Description |
|--------|-------------|
| `get_vault_stats()` | Get vault statistics (note count, CLI/REST status) |
| `check_status()` | Check CLI and REST availability |

## Configuration

In `config.py`:

```python
VAULT_PATH = "C:/Users/light/Documents/Personal Notes/"  # Path to Obsidian vault
OBSIDIAN_PORT = 27123  # Obsidian Local REST API port
OBSIDIAN_API_KEY = "your-api-key"  # For REST API authentication
```

The `ObsidianManager` automatically uses these settings.

## Error Handling

All errors are handled gracefully:

1. **CLI not available** → Falls back to REST API
2. **REST API not running** → Returns descriptive error
3. **File not found** → Returns "[Error] file not found"
4. **Network error** → Returns "[Network error] ..."

Example error messages:

```
[read error] Obsidian CLI not found
[write error] Obsidian REST API not responding
[edit error] text not found in Daily/2026-04-12.md
```

## Backward Compatibility

The legacy tools are kept for backward compatibility:

```python
# Old way (REST-only)
from tools.obsidian import read_note, write_note

# New way (CLI + REST)
from tools.obsidian_cli import read, write

# Both work side-by-side!
```

## Testing

Test the implementation:

```bash
# Test CLI availability
python -c "from tools.obsidian_cli import ObsidianManager; m = ObsidianManager(); print(f'CLI: {m.cli_available}, REST: {m.rest_available}')"

# Test read
python -c "from tools.obsidian_cli import read; print(read('README.md'))"

# Test status
python -c "from tools.obsidian_cli import check_status; print(check_status())"
```

## Troubleshooting

### CLI not found

If you see "Obsidian CLI not found":

1. Install Obsidian CLI:
   - Open Obsidian desktop app
   - Go to Settings → General
   - Enable "Command line interface"
   - Restart Obsidian

2. Make sure `obsidian` is in your PATH:
   ```bash
   echo $PATH
   # Should include path to Obsidian installation
   ```

### REST API not responding

If you see "REST API not responding":

1. Enable the Local REST API plugin in Obsidian
2. Make sure the Obsidian app is running
3. Check the port is not blocked by firewall

### Both methods failed

If both CLI and REST fail:

1. Check Obsidian app is running
2. Check CLI is enabled (Settings → Appearance)
3. Check REST API plugin is enabled
4. Check network/firewall settings

## Credits

This implementation builds on:
- [aiobsidian](https://kudato.github.io/aiobsidian/) - Official Python client
- [Obsidian CLI](https://obsidian.md/cli) - Official CLI tool
- Your existing `tools/obsidian_tools.py` - Subprocess wrapper

License: MIT (same as Thinking Partner)
