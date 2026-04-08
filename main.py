from llm import LLM
from agent import Agent
from ui import build_ui, PINK_CSS
from config import UI_PORT
from tools.semantic_search import _reindex_background


def main():
    print("initialising thinking partner...")
    _reindex_background()   # pre-warm vault index in background on startup
    llm   = LLM()
    agent = Agent(llm)

    ui = build_ui(agent)
    print(f">> http://localhost:{UI_PORT}")
    ui.launch(server_port=UI_PORT, share=False, inbrowser=True, css=PINK_CSS)


if __name__ == "__main__":
    main()
