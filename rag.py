import os
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

from config import VAULT_PATH, CHROMA_DB_DIR


class RAG:
    def __init__(self):
        self.embedding = HuggingFaceEmbeddings(
            model_name="all-MiniLM-L6-v2"
        )
        self.db = Chroma(
            persist_directory=CHROMA_DB_DIR,
            embedding_function=self.embedding,
        )

    def ingest(self) -> int:
        """Index all .md files in the vault. Returns number of chunks added."""
        docs = []

        for root, _, files in os.walk(VAULT_PATH):
            for file in files:
                if not file.endswith(".md"):
                    continue
                filepath = os.path.join(root, file)
                rel_path = os.path.relpath(filepath, VAULT_PATH)
                try:
                    with open(filepath, "r", encoding="utf-8") as f:
                        content = f.read()
                    if content.strip():
                        docs.append(Document(
                            page_content=content,
                            metadata={
                                "source": rel_path.replace("\\", "/"),
                                "filename": file,
                            }
                        ))
                except Exception:
                    pass

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=500,
            chunk_overlap=50,
        )
        chunks = splitter.split_documents(docs)

        # Clear old index before re-ingesting
        self.db.delete_collection()
        self.db = Chroma(
            persist_directory=CHROMA_DB_DIR,
            embedding_function=self.embedding,
        )
        self.db.add_documents(chunks)
        return len(chunks)

    def search(self, query: str, k: int = 4) -> tuple[str, list[str]]:
        """Return (formatted_context, list_of_source_files)."""
        results = self.db.similarity_search(query, k=k)
        if not results:
            return "No relevant notes found.", []

        sources = []
        parts = []
        for r in results:
            src = r.metadata.get("source", "unknown")
            if src not in sources:
                sources.append(src)
            parts.append(f"[{src}]\n{r.page_content}")

        return "\n\n---\n".join(parts), sources

    def count(self) -> int:
        """Return number of indexed chunks."""
        try:
            return self.db._collection.count()
        except Exception:
            return 0

    def list_notes(self, filter_kw: str = "") -> list[str]:
        """Walk vault and return matching note paths."""
        notes = []
        kw = filter_kw.lower()
        for root, _, files in os.walk(VAULT_PATH):
            for file in files:
                if file.endswith(".md"):
                    rel = os.path.relpath(
                        os.path.join(root, file), VAULT_PATH
                    ).replace("\\", "/")
                    if not kw or kw in rel.lower():
                        notes.append(rel)
        return sorted(notes)
