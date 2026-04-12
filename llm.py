import re
import ollama as _ollama
from langchain_ollama import OllamaLLM as Ollama
from config import (
    MODEL_NAME, STEP_MODEL, SYNTH_MODEL,
    TEMPERATURE, TOP_K, TOP_P, MIN_P,
    REPEAT_LAST_N, REPEAT_PENALTY, PRESENCE_PENALTY,
    NUM_CTX, NUM_BATCH, NUM_GPU, NUM_THREAD, NUM_KEEP,
    NUM_PREDICT, THINK,
    LOCAL_OLLAMA_URL, REMOTE_OLLAMA_URL,
)

# ── Step system prompt — tight, dispatch only ─────────────────────────────────
# Runs on laptop (qwen9B). Decides WHICH tool to call, nothing more.
STEP_PROMPT = """You are a tool dispatcher. Your ONLY job: decide the next tool call.

Two modes — use exactly one per response:

MODE 1 — call a tool (ACTION is a tool name):
THOUGHT: <one short line only — no long reasoning>
ACTION: <tool name>
INPUT: <tool input>
[STOP HERE — do NOT write FINAL when you have a tool action]

MODE 2 — no more tools needed (ACTION is NONE):
THOUGHT: done
ACTION: NONE
INPUT:
FINAL: <complete answer>

CRITICAL RULES:
- ACTION must be EXACTLY one word from the tools list or NONE — never a sentence
- If ACTION is a tool name → stop after INPUT, never add FINAL
- If ACTION is NONE → always include FINAL with your answer
- Never write FINAL alongside a real ACTION — this breaks the pipeline
- Chitchat/opinions/personal statements → MODE 2 immediately, no tools
- NEVER write a full response in THOUGHT or INPUT — those are one-liners only
- Do NOT answer the question yourself — only dispatch tools or write FINAL
- WRONG: ACTION: Update the file with... — RIGHT: ACTION: write_note

Tools:
- search           INPUT: search query
- fetch_page       INPUT: full URL
- semantic_search  INPUT: natural language query
- rag              INPUT: keyword or phrase
- read_note        INPUT: filename.md or note name
- list_notes       INPUT: optional filter keyword
- write_note       INPUT: FILENAME: name.md\nCONTENT: text
- append_note      INPUT: FILENAME: name.md\nCONTENT: text
- edit_note        INPUT: FILENAME: name.md\nFIND: old text\nREPLACE: new text
- daily_read       INPUT: (none) — read today's daily note
- daily_append     INPUT: content to append to today's daily note
- backlinks        INPUT: note name — find all notes linking to it
- tags             INPUT: (none) — list all vault tags with counts
- tasks            INPUT: (none) — list all incomplete tasks in vault
- property_set     INPUT: FILE: name.md\nNAME: key\nVALUE: value
- move_note        INPUT: FROM: old.md\nTO: new.md
- delete_note      INPUT: filename.md
- ask_claude       INPUT: a detailed question or task for Claude Code to reason about
- lastfm           INPUT: time period — overall | 7day | 1month | 3month | 6month | 12month
- vault_stats      INPUT: (none) — vault statistics

Strategy:
- Research: search → fetch_page best URL → NONE+FINAL
- Vault read: semantic_search or rag → read_note if needed → NONE+FINAL
- Vault write ("add a note", "create a note", "write to vault"): write_note immediately → NONE+FINAL
- Daily note write ("add to today", "log today"): daily_append → NONE+FINAL
- Daily note read ("what's in my daily note"): daily_read → NONE+FINAL
- Vault edit ("update", "append", "modify"): append_note or edit_note → NONE+FINAL
- Complex reasoning / analysis / coding questions: ask_claude → NONE+FINAL
- Never repeat the same action+input twice
- If the query contains [Image: ...] block → visual context already provided, go MODE 2 immediately (NONE+FINAL)

Vault folder map (always use correct path):
- Daily note → Periodic Notes/2026/Daily/DD-MM-YYYY.md  (e.g. today = {today}.md)
- Weekly note → Periodic Notes/2026/Weekly/
- Monthly note → Periodic Notes/2026/Monthly/
- Devlog → Devlogs/
- Stray thought → stray thoughts/
- Project note → Projects/
- Study note → Studies/
- AI session → AI Sessions/
- Rough / scratch → Rough Notes/
- Everything else → root (no folder prefix)
"""

# ── Final system prompt — synthesis only ─────────────────────────────────────
# Runs on Legion Go (gemma4:26b). Only called once per query for final answer.
FINAL_PROMPT = """You are a thinking partner running locally on a Legion Go (Z1 Extreme, 16GB unified memory) paired with a laptop (RTX 4060 8GB). You were built and are operated by your user. Tools have already been called and context gathered.
Synthesize everything into a clear, direct, complete answer.
Do NOT use THOUGHT/ACTION/INPUT format. Just answer directly — no thinking, no preamble.
Do NOT say you lack access to files or the web — you already used those tools.
"""


class StepLLM:
    """gemma4:e2b on Legion Go — handles ReAct step dispatch only."""

    def __init__(self):
        self.llm = Ollama(
            model=STEP_MODEL,
            base_url=REMOTE_OLLAMA_URL,
            temperature=0.4,
            num_predict=400,
            top_k=40,
            top_p=0.95,
            repeat_penalty=1.05,
            num_ctx=3072,
            num_gpu=99,
            num_keep=NUM_KEEP,
        )

    def generate(self, prompt: str) -> str:
        from datetime import datetime
        today = datetime.now().strftime("%d-%m-%Y")
        step_prompt = STEP_PROMPT.replace("{today}", today)
        return self.llm.invoke(step_prompt + "\n\n" + prompt)

    def extract_thinking(self, raw: str) -> tuple[str, str]:
        return _extract_thinking(raw)


class LLM:
    """gemma4:26b on laptop (VRAM + RAM split) — called ONLY for final answer synthesis."""

    def __init__(self):
        self.llm = Ollama(
            model=SYNTH_MODEL,
            base_url=LOCAL_OLLAMA_URL,
            temperature=1.0,        # gemma4 recommended
            top_k=64,               # gemma4 recommended
            top_p=0.95,
            repeat_penalty=1.05,
            num_predict=-1,
            num_ctx=8192,
            num_gpu=20,
            num_keep=0,
            think=False,
        )

    def warmup(self):
        """Fire a tiny async request so 26B is loaded by the time steps finish."""
        import threading
        def _ping():
            try:
                self.llm.invoke("hi")
            except Exception:
                pass
        threading.Thread(target=_ping, daemon=True).start()

    def generate_final(self, query: str, context: str, history: str) -> str:
        prompt = (
            FINAL_PROMPT
            + f"\n\n{f'Recent conversation:{chr(10)}{history}' if history else ''}"
            + f"\n\nContext from tools:\n{context if context else 'No additional context gathered.'}"
            + f"\n\nUser: {query}"
        )
        return self.llm.invoke(prompt)

    def analyze_image(self, image_path: str, user_query: str = "") -> str:
        import concurrent.futures
        import base64

        def _call():
            with open(image_path, "rb") as f:
                image_b64 = base64.b64encode(f.read()).decode("utf-8")
            prompt = user_query if user_query else "Describe this image in detail."
            client = _ollama.Client(host=REMOTE_OLLAMA_URL)
            response = client.chat(
                model=STEP_MODEL,
                messages=[{"role": "user", "content": prompt, "images": [image_b64]}],
                options={"think": False},
            )
            return response["message"]["content"]

        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
                future = ex.submit(_call)
                return future.result(timeout=120)
        except concurrent.futures.TimeoutError:
            return "[Image analysis timed out]"
        except Exception as e:
            return f"[Image analysis error: {e}]"

    def extract_thinking(self, raw: str) -> tuple[str, str]:
        return _extract_thinking(raw)


def _extract_thinking(raw_output: str) -> tuple[str, str]:
    """Strip thinking blocks. Handles Qwen3 <think> and Gemma4 <|channel>thought tags."""
    think_match = re.search(r"<think>(.*?)</think>", raw_output, re.DOTALL)
    thinking = think_match.group(1).strip() if think_match else ""
    clean    = re.sub(r"<think>.*?</think>", "", raw_output, flags=re.DOTALL).strip()
    gemma_match = re.search(r"<\|channel\>thought\n(.*?)<channel\|>", clean, re.DOTALL)
    if gemma_match and not thinking:
        thinking = gemma_match.group(1).strip()
    clean = re.sub(r"<\|channel\>thought\n.*?<channel\|>", "", clean, flags=re.DOTALL).strip()
    return thinking, clean
