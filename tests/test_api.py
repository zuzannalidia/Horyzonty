from dataclasses import replace
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
import api


@pytest.fixture
def client():
    with TestClient(api.app) as client:
        yield client


def collect(ws):
    events = []
    for _ in range(20):
        event = ws.receive_json()
        events.append(event)
        if event["type"] in {"done", "error", "session_reset"}:
            return events
    pytest.fail("Request did not finish")


def test_static_and_health(client):
    assert client.get("/health").json()["mode"] == "demo"
    assert "neo4j_password" not in client.get("/api/config").text
    assert "Your travel notebook" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/../.env").status_code == 404


def test_demo_and_reset(client):
    with client.websocket_connect("/ws", headers={"origin": "http://localhost:8000"}) as ws:
        ws.send_json({"message": "plan", "trip": {"city": "Porto", "duration": 3, "budget": 500}})
        events = collect(ws)
        assert events[0]["state"]["destination"] == "Porto"
        assert "680 PLN" in events[1]["content"]
        assert "exceeds your budget" in events[1]["content"]
        assert "DEMO" in events[1]["content"]
        ws.send_json({"type": "reset"})
        assert collect(ws)[0]["type"] == "session_reset"
        ws.send_json({"message": "plan"})
        assert collect(ws)[0]["state"]["destination"] == "Lisbon"


@pytest.mark.parametrize(
    "raw", ["[]", "null", "bad json", '{"message":2}', '{"message":"  "}', "x" * 16385]
)
def test_invalid_input_does_not_close_socket(client, raw):
    with client.websocket_connect("/ws") as ws:
        ws.send_text(raw)
        assert collect(ws)[0]["type"] == "error"
        ws.send_json({"message": "plan"})
        assert collect(ws)[-1]["type"] == "done"


def test_sessions_are_isolated(client):
    with client.websocket_connect("/ws") as first, client.websocket_connect("/ws") as second:
        first.send_json({"message": "go", "trip": {"city": "Porto"}})
        collect(first)
        second.send_json({"message": "go"})
        assert collect(second)[0]["state"]["destination"] == "Lisbon"


def test_disallowed_origin(client):
    with pytest.raises(WebSocketDisconnect) as error:
        with client.websocket_connect("/ws", headers={"origin": "https://example.net"}):
            pass
    assert error.value.code == 1008


def test_ai_failure_is_sanitized_and_recoverable(client, monkeypatch):
    monkeypatch.setattr(api, "settings", replace(api.settings, mode="ai"))

    async def broken():
        raise RuntimeError("secret_password must not be sent")

    monkeypatch.setattr(api, "get_graph", broken)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"message": "hello"})
        events = collect(ws)
        assert events[0]["type"] == "error"
        assert "secret_password" not in str(events)
        ws.send_json({"type": "reset"})
        assert collect(ws)[0]["type"] == "session_reset"


def test_ai_stream_and_nested_events(client, monkeypatch):
    monkeypatch.setattr(api, "settings", replace(api.settings, mode="ai"))

    class Graph:
        async def astream_events(self, state, version):
            for event in [
                {"event": "on_chain_start", "name": "Planner", "data": {}},
                {
                    "event": "on_chat_model_stream",
                    "name": "ChatOllama",
                    "data": {"chunk": SimpleNamespace(content="Hello")},
                },
                {
                    "event": "on_chain_end",
                    "name": "inner",
                    "data": {"output": {"final_plan": "Wrong duplicate"}},
                },
                {
                    "event": "on_chain_end",
                    "name": "Planner",
                    "data": {
                        "output": {
                            "final_plan": "Final itinerary",
                            "current_plan": "Final itinerary",
                        }
                    },
                },
            ]:
                yield {**event, "metadata": {"langgraph_node": "Planner"}}

    async def graph():
        return Graph()

    monkeypatch.setattr(api, "get_graph", graph)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"message": "plan", "trip": {"city": "Lisbon"}})
        events = collect(ws)
        assert [e["type"] for e in events] == [
            "state_update",
            "stream_start",
            "stream_chunk",
            "stream_end",
            "done",
        ]
        assert events[-2]["content"] == "Final itinerary"
