"""Index local UTF-8 documents with stable IDs; reruns remove outdated chunks."""

import argparse
import hashlib
from pathlib import Path
from config import BASE_DIR, settings


def chunk_id(source: str, index: int, content: str) -> str:
    return hashlib.sha256(f"{source}\0{index}\0{content}".encode()).hexdigest()


def ingest_file(path: Path, store, splitter, batch_size: int = 64) -> int:
    from langchain_core.documents import Document

    text = path.read_text(encoding="utf-8-sig").strip()
    if not text:
        raise ValueError(f"Empty document: {path.name}")
    source = f"local:{path.name}"
    docs = splitter.split_documents(
        [
            Document(
                page_content=f"[{path.stem}]\n{text}",
                metadata={"source": source, "city": path.stem, "verification": "user_supplied"},
            )
        ]
    )
    ids = [chunk_id(source, i, doc.page_content) for i, doc in enumerate(docs)]
    existing = set(store.get(where={"source": source})["ids"])
    # Upsert new content first; leave the old document intact if embeddings fail.
    for offset in range(0, len(docs), batch_size):
        store.add_documents(
            docs[offset : offset + batch_size], ids=ids[offset : offset + batch_size]
        )
    stale = sorted(existing - set(ids))
    if stale:
        store.delete(ids=stale)
    return len(docs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=BASE_DIR / "data" / "raw")
    args = parser.parse_args()
    files = sorted(args.input.glob("*.txt"))
    if not files:
        parser.error(f"No .txt files in {args.input}")
    from langchain_ollama import OllamaEmbeddings
    from langchain_chroma import Chroma
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    embeddings = OllamaEmbeddings(
        model=settings.embedding_model, base_url=settings.ollama_url, client_kwargs={"timeout": 180}
    )
    store = Chroma(persist_directory=str(settings.chroma_path), embedding_function=embeddings)
    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
    for path in files:
        print(f"{path.name}: {ingest_file(path, store, splitter)} chunks")


if __name__ == "__main__":
    main()
