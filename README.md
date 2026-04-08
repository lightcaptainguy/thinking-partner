# Thinking Partner

A fully local AI agent with access to your Obsidian vault, the web, and persistent memory across sessions. Built on Qwen 3.5 9B via Ollama — no cloud, no API keys, runs entirely on your machine.

![UI](https://img.shields.io/badge/UI-Gradio%206-pink) ![LLM](https://img.shields.io/badge/LLM-Qwen%203.5%209B-blue) ![Embeddings](https://img.shields.io/badge/Embeddings-nomic--embed--text-green) ![License](https://img.shields.io/badge/license-MIT-lightgrey)

---

## What it does

- **Thinks in steps** — ReAct reasoning loop: THOUGHT → ACTION → INPUT → FINAL. The model reasons about what tools to call before calling them.
- **Vault access** — reads, writes, appends, and edits notes in your Obsidian vault live via the Local REST API. Semantic search over all your notes using nomic-embed-text embeddings.
- **Web research** — DuckDuckGo search + full page fetch via trafilatura (strips ads/nav, returns clean article text).
- **Persistent memory** — knowledge graph stored across sessions. Every conversation is embedded with nomic-embed-text; semantically relevant past turns surface automatically on your next session.
- **Fact extraction** — gemma3:1b runs in the background after each turn to extract persistent facts (user goals, project details, decisions) into the knowledge graph.
- **File uploads** — attach `.txt`, `.md`, `.pdf`, `.py`, `.cpp`, `.c`, `.h`, `.js` files directly in the UI.
- **Clean UI** — light pink Gradio 6 interface, streaming responses, response timer, reasoning panel toggle.

---

## Architecture

```
User query
    │
    ├─► nomic-embed-text   →  semantic memory retrieval (knowledge graph)
    │
    ├─► Qwen 3.5 9B        →  ReAct reasoning loop only
    │         │
    │    ┌────┴────────────────────────────────────────┐
    │    │ Tools                                        │
    │    │  semantic_search  →  nomic-embed-text        │
    │    │  rag              →  Obsidian full-text       │
    │    │  read/write/edit  →  Obsidian REST API        │
    │    │  search           →  DuckDuckGo               │
    │    │  fetch_page       →  trafilatura              │
    │    └─────────────────────────────────────────────┘
    │
    ├─► nomic-embed-text   →  embed + store turn (background)
    └─► gemma3:1b          →  extract facts into graph (background)
```

Three models, three jobs. Qwen handles reasoning only — no embeddings, no fact extraction.

---

## Stack

| Component | What |
|---|---|
| LLM | Qwen 3.5 9B Q4_K_M via Ollama |
| Embeddings | nomic-embed-text via Ollama |
| Fact extraction | gemma3:1b via Ollama |
| Vault integration | Obsidian Local REST API (port 27123) |
| Web search | DuckDuckGo (duckduckgo-search) |
| Page fetching | trafilatura |
| UI | Gradio 6 |
| Memory | JSON knowledge graph + nomic vector index |

---

## Requirements

- Python 3.10+
- [Ollama](https://ollama.com) installed and running
- [Obsidian](https://obsidian.md) with [Local REST API plugin](https://github.com/coddingtonbear/obsidian-local-rest-api) enabled

### Ollama models

```bash
ollama pull qwen3.5:9b-q4_K_M
ollama pull nomic-embed-text
ollama pull gemma3:1b
```

### Python dependencies

```bash
pip install langchain-ollama gradio duckduckgo-search trafilatura pypdf requests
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

MODEL_NAME = "qwen3.5:9b-q4_K_M"

MAX_STEPS = 8
UI_PORT   = 7860

MEMORY_FILE           = "./memory.json"
VAULT_SESSIONS_FOLDER = "AI Sessions"

# Obsidian Local REST API — get key from Obsidian → Settings → Local REST API
OBSIDIAN_PORT    = 27123
OBSIDIAN_API_KEY = "your-api-key-here"

# Ollama model parameters
TEMPERATURE      = 0.7
TOP_K            = 40
TOP_P            = 0.95
MIN_P            = 0.02
REPEAT_LAST_N    = 128
REPEAT_PENALTY   = 1.05
PRESENCE_PENALTY = 1.1

NUM_CTX    = 8192
NUM_BATCH  = 512
NUM_GPU    = 99
NUM_THREAD = 12
NUM_KEEP   = 24
NUM_PREDICT = -1

THINK = False

# Embedding + memory models
EMBED_MODEL      = "nomic-embed-text"
EMBED_CACHE_FILE = "./embed_cache.json"
EMBED_TOP_K      = 5
FACT_MODEL       = "gemma3:1b"
GRAPH_FILE       = "./memory/knowledge_graph.json"
```

**3. Run**
```bash
python main.py
```

Opens at `http://localhost:7860`

---

## Project structure

```
├── main.py                  # entry point
├── agent.py                 # ReAct loop, tool dispatch, memory
├── llm.py                   # Ollama LLM wrapper + system prompt
├── config.py                # all settings
├── ui.py                    # Gradio interface
├── tools/
│   ├── obsidian.py          # vault read/write/search via REST API
│   ├── semantic_search.py   # nomic-embed-text vault search
│   ├── web_search.py        # DuckDuckGo
│   ├── fetch_page.py        # trafilatura page fetcher
│   └── file_reader.py       # PDF + text file uploads
├── memory/
│   └── knowledge_graph.py   # persistent cross-session memory
├── embed_cache.json          # vault embedding index (auto-generated)
└── memory/
    └── knowledge_graph.json  # persistent facts + turn history (auto-generated)
```

---

## Hardware

Tested on RTX 4060 8GB + 16GB RAM + i7-13700H.
Qwen 3.5 9B Q4_K_M fits in 8GB VRAM. Response time ~5-15s depending on query complexity.

---

## .gitignore

Add these before pushing:
```
memory/knowledge_graph.json
embed_cache.json
memory.json
__pycache__/
*.pyc
```

Your conversation history and vault embeddings stay local.
