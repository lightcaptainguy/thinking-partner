import re
import json
import os
from datetime import datetime

from config import MAX_STEPS, MEMORY_FILE, VAULT_SESSIONS_FOLDER
from tools.web_search import web_search
from tools.fetch_page import fetch_page
from tools.obsidian import search_vault, read_note, write_note, append_note, edit_note, list_notes
from tools.semantic_search import semantic_search
from memory.knowledge_graph import get_relevant_context, store_turn, extract_facts_async


class Agent:
    def __init__(self, llm):
        self.llm = llm
        self.history: list[dict] = []       # [{user, assistant, timestamp}]
        self._session_start = datetime.now()
        self._session_turns: list[dict] = []  # turns in this session only
        self._load_history()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run(self, query: str) -> dict:
        """
        Run the ReAct loop for a user query.

        Returns:
            {
                "answer": str,
                "thoughts": [{"step", "thinking", "thought", "action", "input"}],
                "sources":  [{"type": "web"|"note", "ref": str, "snippet": str}],
            }
        """
        context = ""
        thoughts = []
        sources = []
        # Semantic memory: nomic-embed-text finds relevant past turns + facts
        # instead of blindly dumping last N turns into context
        memory_context   = get_relevant_context(query)
        recent_history   = self._format_history()
        history_text     = "\n\n".join(filter(None, [memory_context, recent_history]))

        seen_actions: set[str] = set()

        for step in range(MAX_STEPS):
            prompt = self._build_prompt(query, context, history_text)
            raw = self.llm.generate(prompt)
            print(f"\n[step {step+1}] raw output:\n{raw[:300]}\n---")

            thinking, clean = self.llm.extract_thinking(raw)

            # If the model ignored the format entirely, nudge it once
            if "THOUGHT:" not in clean and "ACTION:" not in clean and step == 0:
                nudge = (
                    f"{prompt}\n\n"
                    "REMEMBER: You MUST respond with THOUGHT:/ACTION:/INPUT: format.\n"
                    "Start your response with 'THOUGHT:' now.\n"
                )
                raw   = self.llm.generate(nudge)
                thinking, clean = self.llm.extract_thinking(raw)
                print(f"[nudge result]:\n{raw[:300]}\n---")

            thought, action, action_input, final = self._parse(clean)
            print(f"[parsed] thought={thought[:80] if thought else ''} action={action} input={action_input[:80] if action_input else ''} final={'yes' if final else 'no'}")

            thoughts.append({
                "step": step + 1,
                "thinking": thinking,
                "thought": thought,
                "action": action,
                "input": action_input,
            })

            if final:
                self._save_turn(query, final)
                return {"answer": final, "thoughts": thoughts, "sources": sources}

            if action in ("NONE", "", None):
                answer = self.llm.generate_final(query, context, history_text)
                _, answer = self.llm.extract_thinking(answer)
                # Fallback: if generate_final returns empty, use raw output
                if not answer.strip():
                    answer = raw.strip() or "No response generated."
                self._save_turn(query, answer)
                return {"answer": answer, "thoughts": thoughts, "sources": sources}

            action = action.lower().strip()

            # Loop detection — if exact same action+input seen before, force FINAL
            action_key = f"{action}::{action_input[:120]}"
            if action_key in seen_actions:
                context += f"\n\n[Loop detected — {action} with same input repeated. Stop and answer now.]"
                answer = self.llm.generate_final(query, context, history_text)
                _, answer = self.llm.extract_thinking(answer)
                self._save_turn(query, answer)
                return {"answer": answer, "thoughts": thoughts, "sources": sources}
            seen_actions.add(action_key)

            if action == "semantic_search":
                # Guard: skip if query looks like the original user message verbatim
                # (model hallucinating a search on conversational input)
                if action_input.strip().lower() == query.strip().lower():
                    context += "\n\n[semantic_search skipped — query identical to user message]"
                else:
                    result = semantic_search(action_input)
                    context += f"\n\n[Semantic Search — '{action_input}']\n{result}"
                    sources.append({"type": "note", "ref": f"semantic:{action_input}", "snippet": result[:300]})

            elif action == "rag":
                result, files = search_vault(action_input)
                context += f"\n\n[Vault — '{action_input}']\n{result}"
                for f in files:
                    sources.append({"type": "note", "ref": f, "snippet": ""})

            elif action == "search":
                result = web_search(action_input)
                context += f"\n\n[Web — '{action_input}']\n{result}"
                sources.append({"type": "web", "ref": action_input, "snippet": result[:300]})

            elif action == "fetch_page":
                result = fetch_page(action_input)
                context += f"\n\n[Page: {action_input}]\n{result}"
                sources.append({"type": "web", "ref": action_input, "snippet": result[:300]})

            elif action == "read_note":
                # Strip accidental write_note-style formatting
                fn = re.search(r"FILENAME:\s*(.+?)(?:\n|$)", action_input, re.IGNORECASE)
                note_path = fn.group(1).strip() if fn else action_input.strip()
                result = read_note(note_path)
                context += f"\n\n[Note: {note_path}]\n{result}"
                sources.append({"type": "note", "ref": action_input, "snippet": result[:300]})

            elif action == "list_notes":
                notes  = list_notes(action_input)
                result = "\n".join(notes[:50]) if notes else "No notes found."
                context += f"\n\n[Vault file list]\n{result}"

            elif action == "write_note":
                filename, content_body = self._parse_write_input(action_input)
                if filename and content_body:
                    result = write_note(filename, content_body)
                    context += f"\n\n[write_note: {filename}] {result}"
                    sources.append({"type": "note", "ref": filename, "snippet": content_body[:200]})
                    if result.startswith("[OK]"):
                        self._save_turn(query, result)
                        return {"answer": result, "thoughts": thoughts, "sources": sources}
                else:
                    context += "\n\n[write_note] Bad format — need FILENAME: and CONTENT:"

            elif action == "append_note":
                filename, content_body = self._parse_write_input(action_input)
                if filename and content_body:
                    result = append_note(filename, content_body)
                    context += f"\n\n[append_note: {filename}] {result}"
                    sources.append({"type": "note", "ref": filename, "snippet": content_body[:200]})
                    if result.startswith("[OK]"):
                        self._save_turn(query, result)
                        return {"answer": result, "thoughts": thoughts, "sources": sources}
                else:
                    context += "\n\n[append_note] Bad format — need FILENAME: and CONTENT:"

            elif action == "edit_note":
                filename, find_text, replace_text = self._parse_edit_input(action_input)
                if filename and find_text:
                    result = edit_note(filename, find_text, replace_text)
                    context += f"\n\n[edit_note: {filename}] {result}"
                    sources.append({"type": "note", "ref": filename, "snippet": f"{find_text[:80]} → {replace_text[:80]}"})
                    if result.startswith("[OK]"):
                        self._save_turn(query, result)
                        return {"answer": result, "thoughts": thoughts, "sources": sources}
                else:
                    context += "\n\n[edit_note] Bad format — need FILENAME:, FIND:, and REPLACE:"

            else:
                context += f"\n\n[Unknown action: {action}]"

        answer = self.llm.generate_final(query, context, history_text)
        _, answer = self.llm.extract_thinking(answer)
        if not answer.strip():
            answer = "Max steps reached with no clear answer."
        self._save_turn(query, answer)
        return {"answer": answer, "thoughts": thoughts, "sources": sources}

    def clear_history(self):
        """Clear in-memory history and wipe the JSON file."""
        self.history.clear()
        self._session_turns.clear()
        self._session_start = datetime.now()
        try:
            if os.path.exists(MEMORY_FILE):
                os.remove(MEMORY_FILE)
        except Exception:
            pass

    def save_session_to_vault(self) -> str:
        """
        Write the current session as a Markdown note in the vault.
        Returns the path of the written file, or an error string.
        """
        if not self._session_turns:
            return "No turns to save."

        date_str = self._session_start.strftime("%Y-%m-%d")
        time_str = self._session_start.strftime("%H-%M")
        filename = f"{VAULT_SESSIONS_FOLDER}/{date_str} {time_str}.md"

        lines = [
            f"# AI Session — {date_str} {time_str.replace('-', ':')}",
            f"*Generated by Thinking Partner*",
            "",
        ]
        for i, turn in enumerate(self._session_turns, 1):
            lines.append(f"## Turn {i} — {turn.get('timestamp', '')}")
            lines.append(f"**You:** {turn['user']}")
            lines.append("")
            lines.append(f"**Assistant:** {turn['assistant']}")
            lines.append("")
            lines.append("---")
            lines.append("")

        content = "\n".join(lines)
        result = write_note(filename, content)
        return f"{result} → `{filename}`"

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _save_turn(self, user: str, assistant: str):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M")
        turn = {"user": user, "assistant": assistant, "timestamp": ts}

        self.history.append(turn)
        self._session_turns.append(turn)

        # Rolling cap: keep last 50 turns in JSON
        if len(self.history) > 50:
            self.history = self.history[-50:]

        self._persist_json()

        # nomic embeds the turn for semantic retrieval (background)
        store_turn(user, assistant)
        # gemma3:1b extracts persistent facts (background, separate from qwen)
        extract_facts_async(user, assistant)

    def _persist_json(self):
        try:
            with open(MEMORY_FILE, "w", encoding="utf-8") as f:
                json.dump(self.history, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[memory] Failed to save: {e}")

    def _load_history(self):
        if not os.path.exists(MEMORY_FILE):
            return
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                self.history = json.load(f)
            print(f"[memory] Loaded {len(self.history)} past turns from {MEMORY_FILE}")
        except Exception as e:
            print(f"[memory] Could not load history: {e}")
            self.history = []

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _build_prompt(self, query: str, context: str, history: str) -> str:
        parts = []
        if history:
            parts.append(f"Recent conversation:\n{history}")
        if context:
            parts.append(f"Gathered context so far:\n{context}")
        parts.append(f"User query: {query}")
        return "\n\n".join(parts)

    def _parse(self, text: str) -> tuple[str, str, str, str]:
        def _get(pattern, default=""):
            m = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
            return m.group(1).strip() if m else default

        thought = _get(r"THOUGHT:\s*(.*?)(?=ACTION:|INPUT:|FINAL:|$)")
        action  = _get(r"ACTION:\s*(.*?)(?=INPUT:|THOUGHT:|FINAL:|$)", "NONE")
        inp     = _get(r"INPUT:\s*(.*?)(?=THOUGHT:|ACTION:|FINAL:|$)")
        final   = _get(r"FINAL:\s*(.*?)$")

        action = action.split("\n")[0].strip()
        return thought, action, inp, final

    def _parse_edit_input(self, text: str) -> tuple[str, str, str]:
        """Parse 'FILENAME: f.md\\nFIND: old\\nREPLACE: new' from edit_note input."""
        text = text.replace("\\n", "\n")  # model outputs literal \n
        fn_match  = re.search(r"FILENAME:\s*(.+?)(?:\n|$)", text, re.IGNORECASE)
        fi_match  = re.search(r"FIND:\s*(.*?)(?=REPLACE:|$)", text, re.DOTALL | re.IGNORECASE)
        re_match  = re.search(r"REPLACE:\s*(.*)", text, re.DOTALL | re.IGNORECASE)
        filename  = fn_match.group(1).strip() if fn_match else ""
        find_text = fi_match.group(1).strip() if fi_match else ""
        repl_text = re_match.group(1).strip() if re_match else ""
        return filename, find_text, repl_text

    def _parse_write_input(self, text: str) -> tuple[str, str]:
        text = text.replace("\\n", "\n")  # model outputs literal \n
        fn_match = re.search(r"FILENAME:\s*(.+?)(?:\n|$)", text, re.IGNORECASE)
        ct_match = re.search(r"CONTENT:\s*(.*)", text, re.DOTALL | re.IGNORECASE)
        filename = fn_match.group(1).strip() if fn_match else ""
        content  = ct_match.group(1).strip() if ct_match else ""
        return filename, content

    def _format_history(self) -> str:
        if not self.history:
            return ""
        # Last 6 turns for context
        recent = self.history[-6:]
        lines = []
        for turn in recent:
            ts = f" [{turn.get('timestamp', '')}]" if turn.get("timestamp") else ""
            lines.append(f"User{ts}: {turn['user']}")
            lines.append(f"Assistant: {turn['assistant'][:400]}...")
        return "\n".join(lines)
