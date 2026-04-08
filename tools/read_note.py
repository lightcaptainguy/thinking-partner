import os

VAULT_PATH = "C:/Users/light/Documents/Personal Notes"  

def read_note(filename: str) -> str:
    try:
        full_path = os.path.join(VAULT_PATH, filename)

        if not os.path.exists(full_path):
            return "File not found."

        with open(full_path, "r", encoding="utf-8") as f:
            return f.read()

    except Exception as e:
        return f"Error reading file: {str(e)}"