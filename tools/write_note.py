import os
from config import VAULT_PATH


def write_note(filename: str, content: str) -> str:
    """
    Write (or overwrite) a note in the vault.
    filename can include subfolders, e.g. 'Ideas/new-idea.md'.
    Returns a status message.
    """
    try:
        # Safety: stay inside the vault
        full_path = os.path.normpath(os.path.join(VAULT_PATH, filename))
        if not full_path.startswith(os.path.normpath(VAULT_PATH)):
            return "Error: path traversal detected."

        os.makedirs(os.path.dirname(full_path), exist_ok=True)

        mode = "w" if os.path.exists(full_path) else "w"
        with open(full_path, mode, encoding="utf-8") as f:
            f.write(content)

        action = "Updated" if os.path.exists(full_path) else "Created"
        return f"{action} note: {filename}"
    except Exception as e:
        return f"Error writing note: {e}"
