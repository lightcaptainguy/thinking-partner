"""
ask_claude.py — Dispatch complex reasoning tasks to Claude Code via Agent SDK.
Uses the bundled Claude Code CLI from the SDK package.
"""
import os
import sys
import anyio
from claude_agent_sdk import query, ClaudeAgentOptions, ResultMessage, CLINotFoundError, CLIConnectionError

# Add bundled claude.exe directory to PATH so the SDK can find it
_BUNDLED_DIR = os.path.join(
    os.path.dirname(sys.executable),
    "Lib", "site-packages", "claude_agent_sdk", "_bundled"
)
if os.path.isdir(_BUNDLED_DIR) and _BUNDLED_DIR not in os.environ.get("PATH", ""):
    os.environ["PATH"] = _BUNDLED_DIR + os.pathsep + os.environ.get("PATH", "")


def ask_claude(question: str) -> str:
    """Send a reasoning task to Claude Code and return the response."""
    async def _run() -> str:
        try:
            result = ""
            async for message in query(
                prompt=question,
                options=ClaudeAgentOptions(
                    allowed_tools=[],
                    max_turns=3,
                )
            ):
                if isinstance(message, ResultMessage):
                    result = message.result
            return result if result else "[Claude returned no response]"
        except CLINotFoundError:
            return "[Claude Code CLI not found]"
        except CLIConnectionError as e:
            return f"[Claude Code connection error: {e}]"
        except Exception as e:
            return f"[ask_claude error: {e}]"

    return anyio.run(_run)
