import asyncio
import json
from mcp.server.fastmcp import FastMCP

# Import your exact Agent setup
from agent import Agent
from llm import LLM

# Create the full Thinking Partner agent exactly as main.py does
agent = Agent(llm=LLM())

app = FastMCP("thinking-partner")

@app.tool()
async def run_thinking_partner(query: str) -> str:
    """Run the COMPLETE Thinking Partner architecture (exactly as in main.py).

    - gemma4:e2b (Legion Go) → ReAct step dispatch + vision
    - gemma4:26B (laptop)     → final synthesis
    - nomic-embed-text        → semantic memory / RAG / vault search
    - gemma3:1b               → background fact extraction into knowledge graph
    - All your Obsidian tools, web search, trafilatura, ask_claude, etc.

    This is the full 4-model, 2-machine workflow.
    """
    # Agent.run() is synchronous → wrap it safely for MCP
    result: dict = await asyncio.to_thread(agent.run, query)

    # Return the clean answer (Claude Code wants a string)
    # You can change to json.dumps(result, indent=2) if you want full thoughts/sources
    return result["answer"]


if __name__ == "__main__":
    app.run()