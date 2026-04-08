import os


SUPPORTED_TEXT = {".txt", ".md", ".py", ".cpp", ".c", ".h", ".js", ".ts", ".json", ".csv", ".yaml", ".yml"}


def read_uploaded_file(filepath: str) -> str:
    """
    Read an uploaded file and return its text content.
    Supports: plain text, code files, PDF.
    """
    ext = os.path.splitext(filepath)[1].lower()

    if ext == ".pdf":
        return _read_pdf(filepath)
    elif ext in SUPPORTED_TEXT:
        return _read_text(filepath)
    else:
        return f"[Unsupported file type: {ext}]"


def _read_text(filepath: str) -> str:
    try:
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        if len(content) > 24000:
            content = content[:24000] + "\n...[truncated at 24000 chars]"
        return content
    except Exception as e:
        return f"[Error reading file: {e}]"


def _read_pdf(filepath: str) -> str:
    try:
        import pypdf
        reader = pypdf.PdfReader(filepath)
        pages = []
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if text:
                pages.append(f"[Page {i+1}]\n{text}")
        content = "\n\n".join(pages)
        if len(content) > 24000:
            content = content[:24000] + "\n...[truncated at 24000 chars]"
        return content if content else "[PDF has no extractable text]"
    except ImportError:
        return "[pypdf not installed — run: pip install pypdf]"
    except Exception as e:
        return f"[Error reading PDF: {e}]"
