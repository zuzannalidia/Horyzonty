import pytest
from langchain_text_splitters import RecursiveCharacterTextSplitter
from ingest_to_rag import ingest_file


class Store:
    def __init__(self):
        self.docs = {}
        self.fail = False

    def get(self, where):
        return {"ids": [i for i, d in self.docs.items() if d.metadata["source"] == where["source"]]}

    def add_documents(self, docs, ids):
        if self.fail:
            raise RuntimeError("embeddings unavailable")
        self.docs.update(zip(ids, docs))

    def delete(self, ids):
        for i in ids:
            del self.docs[i]


def test_reingestion_updates_stale_chunks_and_preserves_other_sources(tmp_path):
    store = Store()
    splitter = RecursiveCharacterTextSplitter(chunk_size=80, chunk_overlap=10)
    lisbon = tmp_path / "Lisbon.txt"
    porto = tmp_path / "Porto.txt"
    lisbon.write_text("Lisbon travel notes. " * 100, encoding="utf-8")
    porto.write_text("Porto travel notes. " * 10, encoding="utf-8")
    ingest_file(lisbon, store, splitter)
    ingest_file(porto, store, splitter)
    before = set(store.docs)
    ingest_file(lisbon, store, splitter)
    assert set(store.docs) == before
    porto_ids = set(store.get({"source": "local:Porto.txt"})["ids"])
    lisbon.write_text("Changed notes.", encoding="utf-8")
    ingest_file(lisbon, store, splitter)
    assert porto_ids <= set(store.docs)
    assert len(store.get({"source": "local:Lisbon.txt"})["ids"]) == 1
    saved = dict(store.docs)
    store.fail = True
    lisbon.write_text("Another update.", encoding="utf-8")
    with pytest.raises(RuntimeError):
        ingest_file(lisbon, store, splitter)
    assert store.docs == saved
