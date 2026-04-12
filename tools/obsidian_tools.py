import json
import subprocess
import sys
from typing import Dict, Any

# This script acts as the wrapper for executing Obsidian CLI commands safely.
# It is designed to be called by the agent framework.

def execute_obsidian_command(command: str) -> Dict[str, Any]:
    """
    Executes a single Obsidian CLI command using the system shell.
    This function is the core execution layer and uses the Bash tool internally.
    """
    try:
        # Execute the command, capturing output and status
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            check=True,
            timeout=60  # Set a reasonable timeout
        )

        # Return the full result in a structured dictionary
        return {
            "success": True,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "command_executed": command
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "stdout": "",
            "stderr": f"Command timed out after 60 seconds: {command}"
        }
    except subprocess.CalledProcessError as e:
        return {
            "success": False,
            "stdout": "",
            "stderr": f"Command failed with error code {e.returncode}: {e.stderr}"
        }
    except Exception as e:
        return {
            "success": False,
            "stdout": "",
            "stderr": f"An unexpected error occurred: {str(e)}"
        }

def query_obsidian_vault(operation: str, query: str, context_note: str = "") -> Dict[str, Any]:
    """
    A high-level function to abstract Obsidian vault operations for the agent.
    This function will be called by the agent, which will then construct the
    actual Bash command for execution via the Bash tool.
    """
    if operation not in ["read", "search", "create", "link", "list"]:
        return {"success": False, "error": "Invalid operation. Must be one of: 'read', 'search', 'create', 'link', 'list'."}

    # In this stage, we return a structured request for the calling agent
    # to decide which exact CLI command to run.

    return {
        "success": True,
        "requested_operation": operation,
        "query": query,
        "context_note": context_note
    }

# --- Placeholder for linking to the Bash Tool ---
# In the final integration, this script will execute the Bash tool
# based on the structured request from the LLM.
# For now, it serves as the interface definition.
