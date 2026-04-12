# Thinking Partner

A fully local AI agent with access to your Obsidian vault, the web, and persistent memory across sessions. Three models, two machines, zero cloud. No API keys. No data leaving your network.

![UI](https://img.shields.io/badge/UI-Gradio%206-black) ![LLM](https://img.shields.io/badge/LLM-Gemma4%2026B%20MoE-red) ![Steps](https://img.shields.io/badge/Step%20Dispatcher-Gemma4%20E2B-darkred) ![Embeddings](https://img.shields.io/badge/Embeddings-nomic--embed--text-gray) ![License](https://img.shields.io/badge/license-MIT-lightgrey)

---

## What it does

- **Thinks in steps** — ReAct reasoning loop: THOUGHT → ACTION → INPUT → FINAL. A lightweight step model dispatches tool calls; the main model focuses entirely on final synthesis.
- **Vault access** — full Obsidian vault control via the official Obsidian CLI (v1.12+): read, write, append, edit, move, delete, daily notes, backlinks, tags, tasks, frontmatter properties. Semantic search over all notes using nomic-embed-text embeddings. REST API as fallback.
- **Web research** — DuckDuckGo search + full page fetch via trafilatura (strips ads/nav, returns clean article text).
- **Persistent memory** — knowledge graph stored across sessions. Every conversation is embedded with nomic-embed-text; semantically relevant past turns surface automatically on your next session.
- **Fact extraction** — gemma3:1b runs in the background after each turn to extract persistent facts (user goals, project details, decisions) into the knowledge graph.
- **Vision** — upload images directly in the UI. Analyzed by gemma4:e2b on the secondary device (vision is a first-class capability of the Gemma 4 family), description passed to the synthesis model.
- **Claude Code dispatch** — `ask_claude` tool routes complex reasoning or coding tasks to Claude Code CLI via the Agent SDK, response fed back into context.
- **File uploads** — attach `.txt`, `.md`, `.pdf`, `.py`, `.cpp`, `.c`, `.h`, `.js` files directly in the UI.
- **Clean UI** — minimal monospace Gradio 6 interface, response timer, reasoning panel toggle.

---

## Architecture

```
┌──────────────────────────────────────────┐     ┌────────────────────────────────────────┐
│           LAPTOP                         │     │          LEGION GO (secondary)          │
│     RTX 4060 8GB + 16GB RAM              │     │     AMD Z1 Extreme, 16GB unified       │
│                                          │     │                                        │
│  User query                              │     │  gemma4:e2b  ← step dispatcher         │
│      │                                   │     │    ├─ THOUGHT/ACTION/INPUT per step    │
│      ├─► memory retrieval ───────────────┼────►│    ├─ ~3-5s per step, 40-60 tok/s     │
│      │                                   │     │    └─ vision analysis (images)        │
│      ├─► [step loop] ────────────────────┼────►│                                        │
│      │     tool results accumulate       │     │  nomic-embed-text                     │
│      │     on laptop                     │◄────┤    ├─ vault note indexing              │
│      │                                   │     │    ├─ query embedding                 │
│      └─► gemma4:26B MoE  (called ONCE)  │     │    └─ turn embedding (async)          │
│            20 layers VRAM + rest in RAM  │     │                                        │
│            think=False, synthesizes      │     │  gemma3:1b                            │
│            final answer                  │     │    └─ fact extraction (async)         │
│                                          │     │                                        │
└──────────────────────────────────────────┘     └────────────────────────────────────────┘
```

**Four models, two machines, zero cloud.**

| Model | Runs on | Job |
|---|---|---|
| gemma4:26B MoE | Laptop (VRAM+RAM split) | Final answer synthesis — called **once** per query |
| gemma4:e2b | Legion Go | ReAct step dispatch + vision analysis |
| nomic-embed-text | Legion Go | All vector embeddings |
| gemma3:1b | Legion Go | Background fact extraction |

The laptop GPU has zero contention during step dispatch — 26B only fires once per query for the synthesis pass that actually needs 26B reasoning. Everything else runs on the Legion Go. Laptop fans barely spin.

---

## Performance

| Query type | Time |
|---|---|
| Simple chitchat / direct answer | ~20-30s |
| Standard research (2-3 steps) | ~35-50s |
| Complex multi-step (vault + web + Claude) | ~60-90s |
| Vision (image upload) | ~70-90s |
| Long note generation | ~120-340s |

Cold start: 26B model loads in ~10s on first query, stays warm after that.

---

## Stack

| Component | What |
|---|---|
| Synthesis LLM | gemma4:26B MoE (think=False, num_gpu=20 VRAM split) |
| Step dispatcher | gemma4:e2b via Ollama (Legion Go) |
| Vision | gemma4:e2b image analysis (Legion Go) |
| Claude dispatch | claude-agent-sdk → Claude Code CLI |
| Embeddings | nomic-embed-text via Ollama (Legion Go) |
| Fact extraction | gemma3:1b via Ollama (Legion Go) |
| Vault integration | Obsidian CLI (v1.12+) + REST API fallback |
| Web search | DuckDuckGo (duckduckgo-search) |
| Page fetching | trafilatura |
| UI | Gradio 6 |
| Memory | JSON knowledge graph + nomic vector index |

---

## Requirements

- Python 3.10+
- [Ollama](https://ollama.com) installed and running
- [Obsidian](https://obsidian.md) v1.12+ with CLI enabled (Settings → General → Command line interface) and [Local REST API plugin](https://github.com/coddingtonbear/obsidian-local-rest-api) for fallback
- [Claude Code](https://claude.ai/code) installed (for `ask_claude` tool)

### Laptop — Ollama models

```bash
ollama pull gemma4:26b
```

### Secondary device — Ollama models

```bash
ollama pull gemma4:e2b
ollama pull nomic-embed-text
ollama pull gemma3:1b
```

### Python dependencies

```bash
pip install langchain-ollama gradio duckduckgo-search trafilatura pypdf requests claude-agent-sdk anyio
```

---

## Setup

**1. Clone**
```bash
git clone https://github.com/yourusername/thinking-partner
cd thinking-partner
```

**2. Create `config.py`**

`config.py` is not included in the repo — create it yourself in the project root:

```python
VAULT_PATH = "C:/Users/you/Documents/Your Vault"

MODEL_NAME  = "gemma4:26b"             # synthesis model (laptop)
STEP_MODEL  = "gemma4:e2b"             # step dispatcher (secondary device)
SYNTH_MODEL = "gemma4:26b"

MAX_STEPS = 5
UI_PORT   = 7860

MEMORY_FILE           = "./memory.json"
VAULT_SESSIONS_FOLDER = "AI Sessions"

# Obsidian Local REST API — get key from Obsidian → Settings → Local REST API
OBSIDIAN_PORT    = 27123
OBSIDIAN_API_KEY = "your-api-key-here"

# Ollama model parameters (laptop — synthesis model)
TEMPERATURE      = 1.0
TOP_K            = 64
TOP_P            = 0.95
MIN_P            = 0.0
REPEAT_LAST_N    = 64
REPEAT_PENALTY   = 1.05
PRESENCE_PENALTY = 0.0

NUM_CTX     = 8192
NUM_BATCH   = 512
NUM_GPU     = 20       # layers in VRAM — tune based on your VRAM
NUM_THREAD  = 12
NUM_KEEP    = 0
NUM_PREDICT = -1       # unlimited

THINK = False          # gemma4 think=False for speed

# Embedding + memory models
EMBED_MODEL      = "nomic-embed-text"
EMBED_CACHE_FILE = "./embed_cache.json"
EMBED_TOP_K      = 5
FACT_MODEL       = "gemma3:1b"
GRAPH_FILE       = "./memory/knowledge_graph.json"

# Distributed inference
LOCAL_OLLAMA_URL  = "http://localhost:11434"    # laptop (synthesis)
REMOTE_OLLAMA_URL = "http://localhost:11434"    # replace with secondary device IP
```

**3. Set up the secondary device**

On the secondary device (Legion Go, old laptop, desktop — anything on the same network):

```powershell
# expose Ollama on the network
$env:OLLAMA_HOST = "0.0.0.0"
ollama serve

# pull the models
ollama pull gemma4:e2b
ollama pull nomic-embed-text
ollama pull gemma3:1b
```

Find its local IP (`ipconfig` on Windows, `ip a` on Linux), then in `config.py`:
```python
REMOTE_OLLAMA_URL = "http://192.168.x.x:11434"
```

**Single machine works fine** — leave both URLs as `http://localhost:11434`.

**4. Run**
```bash
python main.py
```

Opens at `http://localhost:7860`. Also accessible from other devices on the same network.

---

## How the step dispatch works

The ReAct loop is split by cognitive load:

- **Step dispatcher (gemma4:e2b on Legion Go)** — decides which tool to call at each step. Fast, lightweight, 40-60 tok/s on Z1 Extreme unified memory. Typical step: 3-5s.
- **Synthesis model (gemma4:26B on laptop)** — called exactly once per query to synthesize the final answer from all gathered context. VRAM+RAM split (num_gpu=20), think=False.

For a typical 3-step research query:
```
3 steps × 5s (gemma4:e2b) + 1 final × 20s (gemma4:26B) ≈ 35s total
vs. previous single-model: 4 × 30s = 120s+
```

---

## Autonomous overnight session

This system extended itself. Left running overnight with Claude Code as the execution harness:

```
Claude Code (harness + file editor)
    │
    ├─► qwen3.5:9b — planning, code generation, file edits, code review
    │       │
    │       └─► MCP: run_thinking_partner(query) ──► full 4-model pipeline
    │                   ├─ gemma4:e2b    — step dispatch, tool routing
    │                   ├─ gemma4:26B    — reasoning, synthesis
    │                   ├─ nomic         — vault context retrieval
    │                   └─ gemma3:1b     — fact extraction
    │
    └─► edits agent.py, obsidian_cli.py, tools/__init__.py, mcp_thinking_partner.py
```

The models autonomously:
- Designed and implemented the Obsidian CLI abstraction layer (`obsidian_cli.py` + `tools/__init__.py`)
- Built the MCP server (`mcp_thinking_partner.py`) that connects Claude Code to the thinking partner
- Added tools they identified as missing (`vault_stats`, `check_status`, `daily_note` routing)
- Reviewed their own code against the existing agent architecture
- Defined all steps, checks, and fallback logic without being asked

Five models, two machines, one night. Zero human intervention after the initial prompt.

---

## MCP server

The agent exposes itself as an MCP tool via `mcp_thinking_partner.py`, allowing Claude Code (and any MCP-compatible client) to dispatch queries through the full 4-model pipeline:

```python
# Any Claude Code session can call:
mcp__thinking-partner__run_thinking_partner(query="your question")
```

This means Claude Code can use the thinking partner as a reasoning backend — e2b dispatches tools, 26B synthesizes, and the result comes back as a string. Configure in your Claude settings as a stdio MCP server:

```json
{
  "mcpServers": {
    "thinking-partner": {
      "command": "python",
      "args": ["C:/path/to/qwen/mcp_thinking_partner.py"]
    }
  }
}
```

---

## Vault tools (Obsidian CLI)

Requires Obsidian v1.12+ with CLI enabled (Settings → General → Command line interface).

| Tool | What it does |
|---|---|
| `read_note` | Read any note by name or path |
| `write_note` | Create or overwrite a note |
| `append_note` | Append to an existing note |
| `edit_note` | Find-and-replace within a note |
| `daily_read` | Read today's daily note |
| `daily_append` | Append to today's daily note |
| `backlinks` | Find all notes linking to a note |
| `tags` | List all vault tags with counts |
| `tasks` | List all incomplete tasks in vault |
| `property_set` | Set a frontmatter property |
| `move_note` | Move/rename a note |
| `delete_note` | Delete a note |
| `list_notes` | List notes with optional filter |
| `semantic_search` | Embedding-based semantic search |
| `rag` | Keyword search via REST API |

---

## Vision

Upload any `.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`, or `.bmp` file in the UI. The image is:
1. Base64-encoded and sent to gemma4:e2b on the Legion Go
2. e2b describes it (3-5 sentences, concise)
3. Description + original query passed to gemma4:26B for synthesis

Keeps vision processing off the laptop entirely — no RAM pressure on the synthesis model.

---

## Project structure

```
├── main.py                      # entry point
├── agent.py                     # ReAct loop, tool dispatch, memory
├── llm.py                       # LLM + StepLLM classes, system prompts
├── mcp_thinking_partner.py      # MCP server — exposes agent to Claude Code
├── config.py                    # all settings (gitignored)
├── ui.py                        # Gradio interface
├── tools/
│   ├── obsidian_cli.py          # Obsidian CLI wrapper (read/write/daily/tags/tasks/etc.)
│   ├── obsidian.py              # REST API fallback
│   ├── __init__.py              # unified vault interface (CLI → REST fallback)
│   ├── semantic_search.py       # nomic-embed-text vault search
│   ├── web_search.py            # DuckDuckGo
│   ├── fetch_page.py            # trafilatura page fetcher
│   ├── file_reader.py           # PDF + text file uploads
│   ├── ask_claude.py            # Claude Code dispatch via Agent SDK
│   └── lastfm.py                # Last.fm music taste API
├── memory/
│   └── knowledge_graph.py       # persistent cross-session memory
├── embed_cache.json              # vault embedding index (auto-generated, gitignored)
└── memory/
    └── knowledge_graph.json      # persistent facts + turn history (auto-generated, gitignored)
```

---

## Hardware

**Laptop (synthesis):** RTX 4060 8GB + 16GB RAM + i7-13700H
- gemma4:26B MoE Q4_K_M — num_gpu=20 splits 20 layers into VRAM, rest in system RAM
- think=False — eliminates hidden reasoning token overhead
- Called once per query — no contention during step dispatch phase
- Fans barely spin — GPU at ~30% normal load due to MoE sparse activation

**Secondary (everything else):** Legion Go (AMD Ryzen Z1 Extreme, 16GB unified memory)
- gemma4:e2b — step dispatch at 40-60 tok/s + vision analysis
- nomic-embed-text — vault indexing + query/turn embeddings
- gemma3:1b — background fact extraction
- 120 GB/s unified memory bandwidth — no PCIe bottleneck between CPU/GPU
- Stays cold — MoE active params are sparse, bandwidth-bound not compute-bound

**Single machine:** set both `LOCAL_OLLAMA_URL` and `REMOTE_OLLAMA_URL` to `http://localhost:PORT`.

---

## .gitignore

```
config.py
memory/knowledge_graph.json
embed_cache.json
memory.json
__pycache__/
*.pyc
.DS_Store
```

Your config, conversation history, and vault embeddings stay local.
