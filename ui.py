import os
import time
import gradio as gr
from llm import LLM
from agent import Agent
from tools.obsidian import vault_stats as get_obsidian_stats
from tools.file_reader import read_uploaded_file
from config import UI_PORT

PINK_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Share+Tech+Mono&display=swap');

* { box-sizing: border-box; }

/* ── Base ── */
body, .gradio-container {
    background: #ffffff !important;
    font-family: 'Share Tech Mono', 'Courier New', monospace !important;
    color: #555555 !important;
}

.gradio-container {
    max-width: 100% !important;
    width: 100% !important;
    min-height: 100vh !important;
    margin: 0 !important;
    padding: 24px 40px !important;
}

/* Strip all Gradio chrome */
.block, .panel, .gap, .form {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
}

/* ── Chatbot — pure void ── */
#chatbox, #chatbox > *, .chatbot, .chatbot > *,
div[data-testid="chatbot"], div[data-testid="chatbot"] > *,
.wrap, .message-wrap, .bubble-wrap {
    background: #ffffff !important;
    border: none !important;
    border-radius: 0 !important;
    box-shadow: none !important;
}

/* Hide copy buttons and avatar icons */
.copy-btn, button[title="Copy"], .message-buttons,
.avatar-container,
[data-testid="bot-avatar"], [data-testid="user-avatar"] {
    display: none !important;
}

/* Hide top-right user menu */
[data-testid="user-menu"], .user-menu, #user-menu { display: none !important; }

/* Font throughout */
.chatbot *, #chatbox * {
    font-family: 'Share Tech Mono', 'Courier New', monospace !important;
}

/* ── User message row — push to right ── */
.message-row.user-row {
    display: flex !important;
    justify-content: flex-end !important;
    margin-bottom: 20px !important;
}

/* ── User message bubble ── */
.message.user,
div.user,
.bubble-wrap.user,
.bubble-wrap.user .message {
    background: transparent !important;
    color: #aaaaaa !important;
    border: none !important;
    border-right: 1px solid #cc0000 !important;
    border-radius: 0 !important;
    font-size: 0.80em !important;
    padding: 4px 14px 4px 0 !important;
    width: 48% !important;
    max-width: 48% !important;
    min-width: 180px !important;
    text-align: right !important;
    letter-spacing: 0.04em !important;
    box-shadow: none !important;
    line-height: 1.6 !important;
    word-wrap: break-word !important;
}

/* Force user text color */
.message.user *, .bubble-wrap.user * {
    color: #aaaaaa !important;
}

/* ── Bot message — full width, clean text ── */
.message.bot {
    background: transparent !important;
    color: #1a1a1a !important;
    border: none !important;
    border-radius: 0 !important;
    font-size: 0.86em !important;
    padding: 0 0 14px 0 !important;
    max-width: 100% !important;
    box-shadow: none !important;
    line-height: 1.9 !important;
    margin-bottom: 4px !important;
}

/* Red ▲ separator line after every bot response */
.message.bot::after {
    content: '▲';
    display: block;
    color: #cc0000;
    font-size: 0.85em;
    margin-top: 14px;
    padding-bottom: 2px;
    border-bottom: 1px solid #000000;
    letter-spacing: 0.2em;
    padding-left: 1px;
}

.message strong, .message b { color: #000000 !important; }
.message em, .message i   { color: #333333 !important; }

/* ── Tables ── */
.message table {
    border-collapse: collapse !important;
    width: 100% !important;
    margin: 10px 0 !important;
}
.message th {
    color: #cc0000 !important;
    border-bottom: 1px solid #cc0000 !important;
    padding: 4px 12px 4px 0 !important;
    text-align: left !important;
    font-size: 0.82em !important;
    letter-spacing: 0.08em !important;
    text-transform: uppercase !important;
}
.message td {
    color: #1a1a1a !important;
    border-bottom: 1px solid #e0e0e0 !important;
    padding: 4px 12px 4px 0 !important;
    font-size: 0.84em !important;
}

.message h1, .message h2, .message h3 {
    color: #cc0000 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.12em !important;
    margin: 10px 0 4px 0 !important;
}

/* ── Inline code and blocks ── */
.prose code, .md code, code {
    background: #161616 !important;
    color: #cc0000 !important;
    border-radius: 0 !important;
    padding: 1px 6px !important;
    font-size: 0.87em !important;
}

pre {
    background: #111111 !important;
    border: none !important;
    border-left: 2px solid #1e1e1e !important;
    border-radius: 0 !important;
    padding: 12px 16px !important;
    margin: 8px 0 !important;
}

pre code { background: transparent !important; padding: 0 !important; }

/* ── Input area — separated by a single white line ── */
.input-row {
    border-top: 1px solid #000000 !important;
    padding-top: 10px !important;
    margin-top: 6px !important;
}

textarea {
    background: transparent !important;
    color: #111111 !important;
    border: none !important;
    border-radius: 0 !important;
    font-family: 'Share Tech Mono', 'Courier New', monospace !important;
    font-size: 0.95em !important;
    padding: 8px 0 !important;
    resize: none !important;
    letter-spacing: 0.03em !important;
    line-height: 1.7 !important;
}

textarea:focus {
    outline: none !important;
    box-shadow: none !important;
}

textarea::placeholder {
    color: #2a2a2a !important;
    letter-spacing: 0.08em !important;
}

/* ── Buttons — ghost text style ── */
button {
    background: transparent !important;
    color: #333333 !important;
    border: none !important;
    border-radius: 0 !important;
    font-family: 'Share Tech Mono', 'Courier New', monospace !important;
    font-size: 0.72em !important;
    font-weight: 400 !important;
    padding: 6px 0 !important;
    cursor: pointer !important;
    letter-spacing: 0.14em !important;
    text-transform: uppercase !important;
    transition: color 0.1s !important;
}

button:hover {
    background: transparent !important;
    color: #cc0000 !important;
}

button.primary, button[variant="primary"] {
    color: #cc0000 !important;
    border-bottom: 1px solid #cc0000 !important;
    padding-bottom: 4px !important;
}

button.primary:hover, button[variant="primary"]:hover {
    color: #ff2222 !important;
    border-color: #ff2222 !important;
}

/* ── Sidebar ── */
.sidebar-box textarea {
    background: transparent !important;
    border: none !important;
    border-bottom: 1px solid #1a1a1a !important;
    font-size: 0.72em !important;
    color: #333333 !important;
    line-height: 1.7 !important;
    padding: 4px 0 !important;
}

/* ── Labels ── */
label, .label-wrap span {
    color: #2a2a2a !important;
    font-size: 0.66em !important;
    letter-spacing: 0.14em !important;
    text-transform: uppercase !important;
    font-weight: 400 !important;
}

/* ── Checkbox ── */
input[type="checkbox"] { accent-color: #cc0000 !important; }

/* ── File upload — minimal ── */
.file-preview, .upload-btn-wrapper, [data-testid="file"] {
    border: none !important;
    border-bottom: 1px solid #1a1a1a !important;
    border-radius: 0 !important;
    background: transparent !important;
}

/* ── Info panels ── */
.info-panel {
    background: transparent !important;
    border: none !important;
    border-left: 1px solid #cc0000 !important;
    padding: 6px 12px !important;
    margin-top: 8px !important;
    font-size: 0.78em !important;
    color: #404040 !important;
}

.info-panel *, .info-panel p, .info-panel li,
.info-panel strong, .info-panel b, .info-panel em,
.info-panel span, .info-panel div {
    color: #404040 !important;
}

.info-panel code {
    background: transparent !important;
    color: #cc0000 !important;
}

/* ── Prose in panels ── */
.prose p, .prose li, .md p, .md li {
    color: #1a1a1a !important;
    font-family: 'Share Tech Mono', 'Courier New', monospace !important;
    line-height: 1.9 !important;
}

.prose h1, .prose h2, .prose h3, .md h3 {
    color: #cc0000 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.12em !important;
}

/* ── Scrollbar ── */
::-webkit-scrollbar { width: 2px; }
::-webkit-scrollbar-track { background: #ffffff; }
::-webkit-scrollbar-thumb { background: #cc0000; border-radius: 0; }

/* ── Timer ── */
.timer-label p {
    color: #666666 !important;
    font-size: 0.65em !important;
    text-align: right !important;
    letter-spacing: 0.12em !important;
    text-transform: uppercase !important;
    margin: 2px 0 0 0 !important;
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
            if ref.startswith("semantic:"):
                continue
            if s["type"] == "note":
                lines.append(f"`{ref}`")
            else:
                lines.append(f"{ref}")
        if len(lines) == 1:
            return ""
        return "\n\n".join(lines)

    def handle_message(message, history, show_thinking, uploaded_file):
        history = history or []
        if not message.strip() and not uploaded_file:
            yield history, history, gr.update(), gr.update(), gr.update(visible=False), gr.update(visible=False), gr.update()
            return

        full_query = message.strip()
        display_msg = message if message.strip() else (os.path.basename(uploaded_file) if uploaded_file else "")
        is_image = uploaded_file is not None and os.path.splitext(uploaded_file)[1].lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}

        # Non-image file: read immediately (fast)
        if uploaded_file is not None and not is_image:
            filename = os.path.basename(uploaded_file)
            file_content = read_uploaded_file(uploaded_file)
            full_query = f"{full_query}\n\n[Attached: {filename}]\n{file_content}" if full_query else f"[File: {filename}]\n{file_content}"

        if not full_query.strip() and not is_image:
            yield history, history, gr.update(), gr.update(), gr.update(visible=False), gr.update(visible=False), gr.update()
            return

        pending = list(history) + [
            {"role": "user",      "content": display_msg},
            {"role": "assistant", "content": "analyzing image..." if is_image else "..."},
        ]
        yield pending, pending, gr.update(value=""), gr.update(value=None), gr.update(value="", visible=False), gr.update(value="", visible=False), gr.update(value="")

        # Image analysis happens after first yield so UI stays responsive
        if is_image:
            filename = os.path.basename(uploaded_file)
            original_query = full_query or "Describe this image in detail."
            image_desc = agent.llm.analyze_image(uploaded_file, user_query=f"{original_query}\n\nBe concise, 3-5 sentences max.")
            image_desc = image_desc[:600] + "..." if len(image_desc) > 600 else image_desc
            full_query = f"{original_query}\n\n[Image: {filename}]\n{image_desc}"

        t0      = time.time()
        result  = agent.run(full_query)
        elapsed = time.time() - t0

        answer      = result["answer"]
        thoughts_md = _format_thoughts(result["thoughts"]) if show_thinking else ""
        sources_md  = _format_sources(result["sources"])
        timer_txt   = f"{elapsed:.1f}s"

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
        return f"{stats['notes']} notes  ·  obsidian"

    def clear_chat():
        agent.clear_history()
        return [], [], gr.update(value=""), gr.update(value="", visible=False), gr.update(value="", visible=False)

    def save_session():
        result = agent.save_session_to_vault()
        return gr.update(value=result, visible=True)

    # ── Layout ────────────────────────────────────────────────────────
    with gr.Blocks(title="Thinking Partner") as demo:

        # Minimal header — single line
        gr.Markdown(
            "<div style='"
            "padding:0 0 10px 0;"
            "border-bottom:1px solid #1e1e1e;"
            "margin-bottom:22px;"
            "display:flex;"
            "align-items:baseline;"
            "justify-content:space-between;"
            "'>"
            "<span style='font-size:0.72em; color:#cc0000; letter-spacing:0.22em; font-family:\"Share Tech Mono\",monospace;'>THINKING PARTNER</span>"
            "<span style='font-size:0.60em; color:#252525; letter-spacing:0.15em; font-family:\"Share Tech Mono\",monospace;'>LOCAL · VAULT · WEB · MEMORY</span>"
            "</div>"
        )

        with gr.Row(equal_height=False):
            # ── Sidebar ───────────────────────────────────────────────
            with gr.Column(scale=1, min_width=160):
                gr.Textbox(
                    label="vault",
                    value=get_vault_stats(),
                    interactive=False,
                    lines=2,
                    elem_classes=["sidebar-box"],
                )
                save_btn      = gr.Button("save session", size="sm")
                save_status   = gr.Textbox(label="", interactive=False, visible=False, lines=1)
                clear_btn     = gr.Button("clear memory", size="sm")
                show_thinking = gr.Checkbox(label="show reasoning", value=False)

            # ── Chat ──────────────────────────────────────────────────
            with gr.Column(scale=5):
                history_state = gr.State([])

                chatbot = gr.Chatbot(
                    elem_id="chatbox",
                    show_label=False,
                    height=560,
                )
                timer_display = gr.Markdown(value="", elem_classes=["timer-label"])

                # Clean input row — red top line via CSS class
                with gr.Row(elem_classes=["input-row"]):
                    msg_box  = gr.Textbox(
                        placeholder="what are your commands?",
                        show_label=False,
                        scale=5,
                        lines=3,
                    )
                    send_btn = gr.Button("execute", variant="primary", scale=1)

                # File upload below — minimal
                uploaded_file = gr.File(
                    label="attach file",
                    file_types=[".txt", ".md", ".pdf", ".py", ".cpp", ".c", ".h", ".js", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"],
                    height=48,
                )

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
    ui.launch(server_name="0.0.0.0", server_port=UI_PORT, share=False, inbrowser=True)
