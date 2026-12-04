"""Exercise the compiled LangGraph with controlled model/provider responses."""

from types import SimpleNamespace
import pytest
from langchain_core.messages import AIMessage


@pytest.fixture(scope="module")
def engine():
    import orchestrator

    yield orchestrator
    orchestrator.driver.close()
    import tools

    tools.driver.close()


def test_original_graph_compiles_and_plans(engine, monkeypatch):
    class Session:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def run(self, *args, **kwargs):
            return [
                {
                    "name": "Test museum",
                    "category": "museum",
                    "cost": 0,
                    "free": True,
                    "description": "Test fixture",
                    "neighbourhood": "Centre",
                }
            ]

    monkeypatch.setattr(engine, "driver", SimpleNamespace(session=Session))
    monkeypatch.setattr(engine, "_ensure_city_in_graph", lambda city: None)
    monkeypatch.setattr(engine, "ensure_city_in_chroma", lambda city: None)
    monkeypatch.setattr(
        engine, "get_best_context", lambda *args, **kwargs: ("Test context", ["test document"])
    )
    monkeypatch.setattr(
        engine, "search_flights", lambda *args, **kwargs: [{"airline": "Test Air", "price": 320}]
    )
    monkeypatch.setattr(
        engine, "search_hotels", lambda *args, **kwargs: [{"name": "Test hotel", "price": 180}]
    )
    monkeypatch.setattr(
        engine, "get_weather", lambda *args, **kwargs: {"forecast": [], "source": "unavailable"}
    )
    monkeypatch.setattr(
        engine,
        "llm_stream",
        SimpleNamespace(invoke=lambda prompt: AIMessage(content="Test itinerary")),
    )
    state = {
        "messages": [],
        "city": "Lisbon",
        "budget": 2000,
        "duration": 3,
        "departure_date": "",
        "user_message": "plan a trip to Lisbon",
        "conversation_history": [],
        "current_plan": "",
        "intent": "",
        "research_data": {},
        "flights_hotels": {},
        "weather_data": {},
        "final_plan": "",
    }
    result = engine.app_graph.invoke(state)
    assert result["intent"] == "new_trip"
    assert result["flights_hotels"]["total_cost"] == 680
    assert result["flights_hotels"]["nights"] == 2
    assert result["final_plan"].endswith("Test itinerary")
    assert result["conversation_history"][-1]["role"] == "assistant"


def test_food_allocation_never_exceeds_remainder(engine):
    for remainder in [0, 20, 100, 1000]:
        food, activities = engine._split_remaining_budget(remainder, 3)
        assert food * 3 + activities <= remainder


def test_unknown_weather_is_not_invented(engine):
    context, sources = engine._build_planner_weather_context([], 3, "unavailable")
    assert "Do not invent" in context
    assert sources == []


def test_real_chroma_reingestion_without_model_download(tmp_path):
    from langchain_core.embeddings import Embeddings
    from langchain_chroma import Chroma
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    from ingest_to_rag import ingest_file

    class OfflineEmbeddings(Embeddings):
        def embed_documents(self, texts):
            return [[float(len(t)), 1.0, 2.0] for t in texts]

        def embed_query(self, text):
            return [float(len(text)), 1.0, 2.0]

    store = Chroma(
        collection_name="ingestion-test",
        persist_directory=str(tmp_path / "chroma"),
        embedding_function=OfflineEmbeddings(),
    )
    doc = tmp_path / "Lisbon.txt"
    doc.write_text("Source notes. " * 100, encoding="utf-8")
    splitter = RecursiveCharacterTextSplitter(chunk_size=100, chunk_overlap=10)
    n = ingest_file(doc, store, splitter)
    ingest_file(doc, store, splitter)
    assert len(store.get()["ids"]) == n
    doc.write_text("Replacement notes.", encoding="utf-8")
    ingest_file(doc, store, splitter)
    assert len(store.get()["ids"]) == 1
    assert store.get()["metadatas"][0]["city"] == "Lisbon"


def test_weather_is_unavailable_without_key_and_outside_window(engine):
    import tools

    assert tools.get_weather("Lisbon")["forecast"] == []
    assert tools.get_weather("Lisbon", start_date="2099-01-01")["forecast"] == []
