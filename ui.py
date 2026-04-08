import os
import time
import gradio as gr
from llm import LLM
from agent import Agent
from tools.obsidian import vault_stats as get_obsidian_stats
from tools.file_reader import read_uploaded_file
from config import UI_PORT

PINK_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600&display=swap');

* { box-sizing: border-box; }

body, .gradio-container {
    background: #fdf4f7 !important;
    font-family: 'Inter', system-ui, sans-serif !important;
    color: #3d2535 !important;
}

.gradio-container {
    max-width: 100% !important;
    width: 100% !important;
    min-height: 100vh !important;
    margin: 0 !important;
    padding: 20px 32px !important;
}

/* Kill default gradio cards */
.block, .panel, .gap, .form {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
}

/* Chatbot — no border, blends into page background */
#chatbox, #chatbox > *, .chatbot, .chatbot > *,
div[data-testid="chatbot"], div[data-testid="chatbot"] > *,
.wrap.svelte-byatnx, .message-wrap {
    background: #fdf4f7 !important;
    border: none !important;
    border-radius: 0 !important;
    box-shadow: none !important;
}

#chatbox .wrap, #chatbox .bubble-wrap, #chatbox .message-wrap,
#chatbox > div > div, #chatbox > div {
    background: #fdf4f7 !important;
}

/* Fix bold/strong text invisible in bubbles */
.message strong, .message b,
.message p, .message li, .message span,
.message h1, .message h2, .message h3 {
    color: #3d2535 !important;
}

/* Fix all text inside chatbot */
.chatbot *, #chatbox * {
    color: #3d2535 !important;
}

.message.user {
    background: #fce8ef !important;
    color: #3d2535 !important;
    border-radius: 10px !important;
    border: none !important;
    font-size: 0.9em !important;
    padding: 8px 12px !important;
    max-width: 72% !important;
    margin-left: auto !important;
    box-shadow: none !important;
}

.message.bot {
    background: #fdf4f7 !important;
    color: #3d2535 !important;
    border-radius: 10px !important;
    border: none !important;
    font-size: 0.9em !important;
    padding: 8px 12px !important;
    max-width: 88% !important;
    box-shadow: none !important;
}

/* Input textarea */
textarea {
    background: #ffffff !important;
    color: #3d2535 !important;
    border: 1.5px solid #f2c4d0 !important;
    border-radius: 12px !important;
    font-family: 'Inter', system-ui, sans-serif !important;
    font-size: 0.93em !important;
    padding: 10px 14px !important;
    resize: none !important;
}

textarea:focus {
    outline: none !important;
    border-color: #d4778a !important;
    box-shadow: 0 0 0 3px #f2c4d030 !important;
}

textarea::placeholder { color: #c9a0ad !important; }

/* Buttons */
button {
    background: #f2c4d0 !important;
    color: #3d2535 !important;
    border: none !important;
    border-radius: 10px !important;
    font-family: 'Inter', system-ui, sans-serif !important;
    font-size: 0.85em !important;
    font-weight: 500 !important;
    padding: 8px 16px !important;
    cursor: pointer !important;
    transition: background 0.15s !important;
}

button:hover {
    background: #e8a0b0 !important;
}

button.primary, button[variant="primary"] {
    background: #d4778a !important;
    color: #ffffff !important;
}

button.primary:hover, button[variant="primary"]:hover {
    background: #c45f75 !important;
}

/* Sidebar textbox */
.sidebar-box textarea {
    background: #fff5f8 !important;
    border: 1.5px solid #f2c4d0 !important;
    border-radius: 10px !important;
    font-size: 0.8em !important;
    color: #7a4a5a !important;
    line-height: 1.6 !important;
}

/* Labels */
label, .label-wrap span {
    color: #b06070 !important;
    font-size: 0.78em !important;
    font-weight: 500 !important;
    letter-spacing: 0.3px !important;
}

/* Checkbox */
input[type="checkbox"] { accent-color: #d4778a !important; }

/* File upload */
.file-preview, .upload-btn-wrapper {
    border: 1.5px dashed #f2c4d0 !important;
    border-radius: 10px !important;
    background: #fff5f8 !important;
}

/* Markdown / sources / thoughts */
.prose p, .prose li, .prose h1, .prose h2, .prose h3,
.md p, .md li, .md h3 {
    color: #3d2535 !important;
    font-family: 'Inter', system-ui, sans-serif !important;
}

.prose code, .md code, code {
    background: #fce8ef !important;
    color: #c45f75 !important;
    border-radius: 4px !important;
    padding: 1px 5px !important;
    font-size: 0.88em !important;
}

pre {
    background: #fdf0f3 !important;
    border: 1px solid #f2c4d0 !important;
    border-radius: 8px !important;
    padding: 12px !important;
}

/* Thoughts/sources panel */
.info-panel {
    background: #fff5f8 !important;
    border: 1px solid #f2c4d0 !important;
    border-radius: 10px !important;
    padding: 12px 16px !important;
    margin-top: 8px !important;
    font-size: 0.85em !important;
    color: #3d2535 !important;
}

.info-panel *, .info-panel p, .info-panel li,
.info-panel strong, .info-panel b, .info-panel em,
.info-panel h1, .info-panel h2, .info-panel h3,
.info-panel span, .info-panel div {
    color: #3d2535 !important;
}

.info-panel code {
    background: #fce8ef !important;
    color: #c45f75 !important;
}

/* Scrollbar */
::-webkit-scrollbar { width: 4px; }
::-webkit-scrollbar-track { background: #fdf4f7; }
::-webkit-scrollbar-thumb { background: #f2c4d0; border-radius: 4px; }

/* Timer */
.timer-label p {
    color: #c9a0ad !important;
    font-size: 0.75em !important;
    text-align: right !important;
    margin: 2px 4px 0 0 !important;
}

footer, .built-with { display: none !important; }
"""


def build_ui(agent: Agent) -> gr.Blocks:

    def _format_thoughts(thoughts: list) -> str:
        if not thoughts:
            return ""
        lines = []
        for t in thoughts:
            lines.append(f"**Step {t['step']}**")
            if t.get("thought"):
                lines.append(f"*{t['thought']}*")
            if t.get("action") and t["action"] not in ("NONE", "", None):
                lines.append(f"`{t['action']}` ← `{t['input'][:80]}`")
        return "\n\n".join(lines)

    def _format_sources(sources: list) -> str:
        if not sources:
            return ""
        lines = ["**Sources**"]
        for s in sources:
            ref = s["ref"]
            # Skip semantic search query entries — they're queries, not real sources
            if ref.startswith("semantic:"):
                continue
            if s["type"] == "note":
                lines.append(f"📝 `{ref}`")
            else:
                lines.append(f"🌐 {ref}")
        if len(lines) == 1:  # only the header, nothing to show
            return ""
        return "\n\n".join(lines)

    def handle_message(message, history, show_thinking, uploaded_file):
        # outputs: chatbot, history_state, msg_box, uploaded_file, thinking, sources, timer
        history = history or []
        if not message.strip() and not uploaded_file:
            yield history, history, gr.update(), gr.update(), gr.update(visible=False), gr.update(visible=False), gr.update()
            return

        full_query = message.strip()

        if uploaded_file is not None:
            file_content = read_uploaded_file(uploaded_file)
            filename     = os.path.basename(uploaded_file)
            full_query   = f"{full_query}\n\n[Attached: {filename}]\n{file_content}" if full_query else f"[File: {filename}]\n{file_content}"

        if not full_query.strip():
            yield history, history, gr.update(), gr.update(), gr.update(visible=False), gr.update(visible=False), gr.update()
            return

        display_msg = message if message.strip() else f"📎 {os.path.basename(uploaded_file)}"

        # Yield user msg + placeholder immediately — chat stays visible while agent runs
        pending = list(history) + [
            {"role": "user",      "content": display_msg},
            {"role": "assistant", "content": "thinking..."},
        ]
        yield pending, pending, gr.update(value=""), gr.update(value=None), gr.update(value="", visible=False), gr.update(value="", visible=False), gr.update(value="")

        t0      = time.time()
        result  = agent.run(full_query)
        elapsed = time.time() - t0

        answer      = result["answer"]
        thoughts_md = _format_thoughts(result["thoughts"]) if show_thinking else ""
        sources_md  = _format_sources(result["sources"])
        timer_txt   = f"responded in {elapsed:.1f}s"

        pending[-1]["content"] = answer
        yield (
            pending,
            pending,
            gr.update(value=""),
            gr.update(value=None),
            gr.update(value=thoughts_md, visible=bool(thoughts_md)),
            gr.update(value=sources_md,  visible=bool(sources_md)),
            gr.update(value=timer_txt),
        )

    def get_vault_stats():
        stats = get_obsidian_stats()
        return f"✦ {stats['notes']} notes  ·  live via Obsidian API"

    def clear_chat():
        agent.clear_history()
        return [], [], gr.update(value=""), gr.update(value="", visible=False), gr.update(value="", visible=False)

    def save_session():
        result = agent.save_session_to_vault()
        return gr.update(value=f"✓ {result}", visible=True)

    # ── Layout ────────────────────────────────────────────────────────
    with gr.Blocks(title="Thinking Partner") as demo:

        gr.Markdown(
            "<div style='text-align:center; padding: 16px 0 8px 0;'>"
            "<span style='font-size:1.5em; font-weight:600; color:#c45f75; letter-spacing:-0.5px;'>thinking partner</span>"
            "<span style='font-size:0.85em; color:#c9a0ad; margin-left:10px;'>vault · web · local llm</span>"
            "</div>"
        )

        with gr.Row(equal_height=False):
            # ── Sidebar ───────────────────────────────────────────────
            with gr.Column(scale=1, min_width=190):
                gr.Textbox(
                    label="vault",
                    value=get_vault_stats(),
                    interactive=False,
                    lines=2,
                    elem_classes=["sidebar-box"],
                )
                save_btn    = gr.Button("save session", size="sm")
                save_status = gr.Textbox(label="", interactive=False, visible=False, lines=1)
                clear_btn   = gr.Button("clear memory", size="sm")
                show_thinking = gr.Checkbox(label="show reasoning", value=False)

            # ── Chat ──────────────────────────────────────────────────
            with gr.Column(scale=4):
                             # gr.State holds history separately so chatbot is never
                # an input — prevents Gradio from clearing it before first yield
                history_state = gr.State([])
 
                chatbot = gr.Chatbot(
                    elem_id="chatbox",
                    show_label=False,
                    height=580,
                )
                timer_display = gr.Markdown(value="", elem_classes=["timer-label"])
 
                with gr.Row():
                    uploaded_file = gr.File(
                        label="attach file",
                        file_types=[".txt",".md",".pdf",".py",".cpp",".c",".h",".js"],
                        scale=1,
                        height=72,
                    )
                    msg_box  = gr.Textbox(placeholder="ask me anything...", show_label=False, scale=4, lines=2)
                    send_btn = gr.Button("send", variant="primary", scale=1)
 
                thinking_display = gr.Markdown(visible=False, elem_classes=["info-panel"])
                sources_display  = gr.Markdown(visible=False, elem_classes=["info-panel"])
 
        # ── Events ───────────────────────────────────────────────────
        submit_inputs  = [msg_box, history_state, show_thinking, uploaded_file]
        submit_outputs = [chatbot, history_state, msg_box, uploaded_file, thinking_display, sources_display, timer_display]
 
        send_btn.click(handle_message, submit_inputs, submit_outputs, show_progress="hidden")
        msg_box.submit(handle_message, submit_inputs, submit_outputs, show_progress="hidden")
        clear_btn.click(clear_chat, outputs=[chatbot, history_state, msg_box, thinking_display, sources_display])
        save_btn.click(save_session, outputs=[save_status])

    demo.queue()
    return demo


if __name__ == "__main__":
    llm   = LLM()
    agent = Agent(llm)
    ui    = build_ui(agent)
    ui.launch(server_port=UI_PORT, share=False, inbrowser=True)
