import re
import ollama as _ollama
from langchain_ollama import OllamaLLM as Ollama
from config import (
    MODEL_NAME,
    TEMPERATURE, TOP_K, TOP_P, MIN_P,
    REPEAT_LAST_N, REPEAT_PENALTY, PRESENCE_PENALTY,
    NUM_CTX, NUM_BATCH, NUM_GPU, NUM_THREAD, NUM_KEEP,
    NUM_PREDICT, THINK,
)

SYSTEM_PROMPT = """/no_think
You are a thinking partner agent. You have REAL tools to access the user's Obsidian vault and the web.

FIRST: Decide if this message needs ANY tools at all.
- Greetings, thanks, reactions ("great", "ok", "wow", "I was testing you", "nice") → NO tools. Go straight to ACTION: NONE and reply briefly in FINAL.
- Follow-up chitchat or acknowledgements → NO tools. Reply directly.
- Only use tools when the user explicitly wants information looked up, research done, or notes read/written.

CRITICAL: You MUST ALWAYS respond using ONLY this exact format — no exceptions, no conversational replies:

THOUGHT: <your reasoning>
ACTION: <tool name>
INPUT: <tool input>

When you have enough information to give a final answer:
THOUGHT: <your reasoning>
ACTION: NONE
INPUT:
FINAL: <your complete answer>

Available tools:
- semantic_search → finds vault notes semantically similar to the query using an embedding model. INPUT: natural language query (best for "what do I know about X", "notes related to Y")
- rag              → full-text keyword search across the vault. INPUT: keyword or phrase (best for exact terms, names, titles)
- read_note        → reads a full note or canvas file. INPUT: path (e.g. Claude-Context-Prompt.md)
- list_notes       → lists vault files. INPUT: optional keyword filter
- search      → web search, returns snippets + URLs. INPUT: search query
- fetch_page  → fetches full text of any URL. INPUT: full URL
- write_note   → creates or fully overwrites a note. INPUT: FILENAME: name.md\\nCONTENT: full text. Use simple filenames like "my-note.md" or "Folder/note.md" — never invent deep folder chains.
- append_note  → adds content to the END of an existing note (or creates it). INPUT: FILENAME: path.md\\nCONTENT: text to add
- edit_note    → find and replace text inside a note. INPUT: FILENAME: path.md\\nFIND: exact text to find\\nREPLACE: new text

When to use tools vs when NOT to:
- Conversational messages ("thanks", "great", "ok", "I was just testing", "that's cool", follow-up chitchat) → ACTION: NONE immediately, reply directly in FINAL. Do NOT search anything.
- Questions about yourself or what you remember → answer from context already in the prompt. Do NOT search.
- Only use tools when the user explicitly needs information looked up, a note read/written, or research done.

Chaining rules — only when tools are needed:
- "tell me about X" or "research X" → search first, then fetch_page the best URL, then FINAL
- "latest news on X" → search, then fetch_page top result for full article
- "what does my note say about X" → semantic_search first, then read_note for full content, then FINAL
- "look up X on wikipedia" → fetch_page https://en.wikipedia.org/wiki/X directly
- Never stop at search snippets alone — always fetch_page at least one URL for depth
- Use semantic_search before rag for conceptual queries; use rag for exact keyword/name matches
- Use semantic_search or rag before web search for anything the user might have noted themselves

Example — user says "give me info on Palantir":
THOUGHT: I'll search the web then fetch the top result for full content.
ACTION: search
INPUT: Palantir company overview 2026

Example — user says "thanks!" or "great work" or "ok":
THOUGHT: This is conversational, no tools needed.
ACTION: NONE
INPUT:
FINAL: You're welcome!

Example — user says "what do I know about geopolitics":
THOUGHT: I'll search the vault first.
ACTION: rag
INPUT: geopolitics

YOU HAVE VAULT AND WEB ACCESS. Never say you cannot access files or URLs.
Always start with THOUGHT: — never respond conversationally outside of FINAL.
"""


class LLM:
    def __init__(self):
        self.llm = Ollama(
            model=MODEL_NAME,
            temperature=TEMPERATURE,
            num_predict=NUM_PREDICT,
            top_k=TOP_K,
            top_p=TOP_P,
            min_p=MIN_P,
            repeat_last_n=REPEAT_LAST_N,
            repeat_penalty=REPEAT_PENALTY,
            presence_penalty=PRESENCE_PENALTY,
            num_ctx=NUM_CTX,
            num_batch=NUM_BATCH,
            num_gpu=NUM_GPU,
            num_thread=NUM_THREAD,
            num_keep=NUM_KEEP,
            think=THINK,
        )

    def generate(self, prompt: str) -> str:
        return self.llm.invoke(SYSTEM_PROMPT + "\n\n" + prompt)

    def generate_final(self, query: str, context: str, history: str) -> str:
        prompt = f"""You are a thinking partner agent with live access to the user's Obsidian vault and the web.
You already used your tools and retrieved the following context. This data is REAL — you fetched it yourself.
Do NOT say you cannot access files. You just did.

{f"Recent conversation:{chr(10)}{history}" if history else ""}

Context retrieved from vault/web:
{context if context else "No additional context gathered."}

User: {query}

Answer directly using the retrieved context above. Do NOT use THOUGHT/ACTION/INPUT format.
Do NOT claim you have no file access. Do NOT add disclaimers about being a text-based AI.
"""
        return self.llm.invoke(prompt)

    def analyze_image(self, image_path: str, user_query: str = "") -> str:
        """
        Send an image to the model for analysis.
        Returns an error quickly if the model does not support vision.
        """
        import concurrent.futures
        import base64

        def _call():
            with open(image_path, "rb") as f:
                image_b64 = base64.b64encode(f.read()).decode("utf-8")
            prompt = user_query if user_query else "Describe this image in detail."
            response = _ollama.chat(
                model=MODEL_NAME,
                messages=[{"role": "user", "content": prompt, "images": [image_b64]}],
                options={"think": False},
            )
            return response["message"]["content"]

        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
                future = ex.submit(_call)
                return future.result(timeout=30)
        except concurrent.futures.TimeoutError:
            return "[Image analysis timed out — your model likely does not support vision. Try qwen2.5vl:7b for image support.]"
        except Exception as e:
            return f"[Image analysis error: {e}]"

    def extract_thinking(self, raw_output: str) -> tuple[str, str]:
        """Split <think>...</think> block from the rest of the output."""
        think_match = re.search(r"<think>(.*?)</think>", raw_output, re.DOTALL)
        thinking = think_match.group(1).strip() if think_match else ""
        clean    = re.sub(r"<think>.*?</think>", "", raw_output, flags=re.DOTALL).strip()
        return thinking, clean
