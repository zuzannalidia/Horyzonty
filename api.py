import sys

# ── Windows compatibility ─────────────────────────────────────────────────────
# MUST be before ALL other imports: orchestrator.py runs module-level print()
# calls with emoji the moment it is imported, before any later fix can apply.
# Ensure emojis and Unicode in print() work on Windows cmd / PowerShell.
if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# asyncio ProactorEventLoop (Windows default in Python 3.8+) does not support
# all socket operations that uvicorn + WebSockets require.
if sys.platform == "win32":
    import asyncio as _asyncio

    _asyncio.set_event_loop_policy(_asyncio.WindowsSelectorEventLoopPolicy())

import json
import asyncio
import re
import datetime as dt
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
from contextlib import asynccontextmanager
import logging
import importlib
from pathlib import Path
from pydantic import ValidationError
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from config import settings
from schemas import ChatRequest
from request_parsing import extract_budget, extract_duration, extract_date
from demo import demo_plan

logger = logging.getLogger(__name__)
_runtime = None
_runtime_lock = None


async def get_graph():
    global _runtime, _runtime_lock
    if _runtime is None:
        if _runtime_lock is None:
            _runtime_lock = asyncio.Lock()
        async with _runtime_lock:
            if _runtime is None:
                _runtime = await asyncio.to_thread(importlib.import_module, "orchestrator")
    return _runtime.app_graph


@asynccontextmanager
async def lifespan(app):
    global _runtime, _runtime_lock
    yield
    if _runtime is not None:
        await asyncio.to_thread(_runtime.driver.close)
        tool_module = sys.modules.get("tools")
        if tool_module is not None:
            await asyncio.to_thread(tool_module.driver.close)
        _runtime = None
    _runtime_lock = None


_llm = None


def get_llm():
    global _llm
    if _llm is None:
        from langchain_ollama import ChatOllama

        _llm = ChatOllama(
            model=settings.chat_model, base_url=settings.ollama_url, client_kwargs={"timeout": 120}
        )
    return _llm


# Polish inflected city forms → canonical English names.
# "Praga" = Prague (Czech Republic), NOT the Praga district of Warsaw.
POLISH_TO_ENGLISH_CITIES: dict[str, str] = {
    # Poland
    "warszawa": "Warsaw",
    "warszawy": "Warsaw",
    "warszawie": "Warsaw",
    "kraków": "Krakow",
    "krakow": "Krakow",
    "krakowa": "Krakow",
    "krakowie": "Krakow",
    "wrocław": "Wroclaw",
    "wroclaw": "Wroclaw",
    "wrocławia": "Wroclaw",
    "wrocławiu": "Wroclaw",
    "gdańsk": "Gdansk",
    "gdansk": "Gdansk",
    "gdańska": "Gdansk",
    "gdańsku": "Gdansk",
    "poznań": "Poznan",
    "poznan": "Poznan",
    "poznania": "Poznan",
    "poznaniu": "Poznan",
    "łódź": "Lodz",
    "lodz": "Lodz",
    "łodzi": "Lodz",
    "katowice": "Katowice",
    "katowicach": "Katowice",
    "lublin": "Lublin",
    "lublina": "Lublin",
    "lublinie": "Lublin",
    "białystok": "Bialystok",
    "białegostoku": "Bialystok",
    "szczecin": "Szczecin",
    "szczecina": "Szczecin",
    "szczecinie": "Szczecin",
    "bydgoszcz": "Bydgoszcz",
    "bydgoszczy": "Bydgoszcz",
    "gdynia": "Gdynia",
    "gdyni": "Gdynia",
    "toruń": "Torun",
    "torun": "Torun",
    "torunia": "Torun",
    "toruniu": "Torun",
    "zakopane": "Zakopane",
    "zakopanem": "Zakopane",
    "trójmiasto": "Tricity",
    # Western Europe
    "praga": "Prague",
    "pragi": "Prague",
    "pradze": "Prague",
    "paryż": "Paris",
    "paryża": "Paris",
    "paryżu": "Paris",
    "londyn": "London",
    "londynu": "London",
    "londynie": "London",
    "rzym": "Rome",
    "rzymu": "Rome",
    "rzymie": "Rome",
    "wiedeń": "Vienna",
    "wiednia": "Vienna",
    "wiedniu": "Vienna",
    "madryt": "Madrid",
    "madrytu": "Madrid",
    "madrycie": "Madrid",
    "barcelona": "Barcelona",
    "barcelony": "Barcelona",
    "barcelonie": "Barcelona",
    "amsterdam": "Amsterdam",
    "amsterdamu": "Amsterdam",
    "amsterdamie": "Amsterdam",
    "bruksela": "Brussels",
    "brukseli": "Brussels",
    "berlin": "Berlin",
    "berlina": "Berlin",
    "berlinie": "Berlin",
    "monachium": "Munich",
    "frankfurt": "Frankfurt",
    "frankfurtu": "Frankfurt",
    "frankfurcie": "Frankfurt",
    "hamburg": "Hamburg",
    "hamburga": "Hamburg",
    "hamburgu": "Hamburg",
    "drezno": "Dresden",
    "drezna": "Dresden",
    "dreźnie": "Dresden",
    "kopenhaga": "Copenhagen",
    "kopenhagi": "Copenhagen",
    "kopenhadze": "Copenhagen",
    "sztokholm": "Stockholm",
    "sztokholmu": "Stockholm",
    "sztokholmie": "Stockholm",
    "oslo": "Oslo",
    "helsinki": "Helsinki",
    "ateny": "Athens",
    "aten": "Athens",
    "atenach": "Athens",
    "stambuł": "Istanbul",
    "stambułu": "Istanbul",
    "stambule": "Istanbul",
    "lizbona": "Lisbon",
    "lizbony": "Lisbon",
    "lizbonie": "Lisbon",
    "porto": "Porto",
    "sewilla": "Seville",
    "sewilli": "Seville",
    "walencja": "Valencia",
    "walencji": "Valencia",
    "lyon": "Lyon",
    "lyonu": "Lyon",
    "lyonie": "Lyon",
    "marsylia": "Marseille",
    "marsylii": "Marseille",
    "nicea": "Nice",
    "nicei": "Nice",
    "strasburg": "Strasbourg",
    "strasburga": "Strasbourg",
    "strasburgu": "Strasbourg",
    "mediolan": "Milan",
    "mediolanu": "Milan",
    "mediolanie": "Milan",
    "florencja": "Florence",
    "florencji": "Florence",
    "wenecja": "Venice",
    "wenecji": "Venice",
    "neapol": "Naples",
    "neapolu": "Naples",
    "dubrownik": "Dubrovnik",
    "dubrownika": "Dubrovnik",
    "dubrowniku": "Dubrovnik",
    "zurych": "Zurich",
    "zurychu": "Zurich",
    "genewa": "Geneva",
    "genewy": "Geneva",
    "genewie": "Geneva",
    "berno": "Bern",
    "berna": "Bern",
    "bernie": "Bern",
    "edinburgh": "Edinburgh",
    "edynburg": "Edinburgh",
    "edynburga": "Edinburgh",
    "edynburgu": "Edinburgh",
    "reykjavik": "Reykjavik",
    # Eastern / Central Europe
    "budapeszt": "Budapest",
    "budapesztu": "Budapest",
    "budapeszcie": "Budapest",
    "bratysława": "Bratislava",
    "bratysławy": "Bratislava",
    "bratysławie": "Bratislava",
    "bratislava": "Bratislava",
    "lublana": "Ljubljana",
    "lublany": "Ljubljana",
    "lublanie": "Ljubljana",
    "zagrzeb": "Zagreb",
    "zagrzebia": "Zagreb",
    "zagrzebiu": "Zagreb",
    "belgrad": "Belgrade",
    "belgradu": "Belgrade",
    "belgradzie": "Belgrade",
    "bukareszt": "Bucharest",
    "bukaresztu": "Bucharest",
    "bukareszcie": "Bucharest",
    "sofia": "Sofia",
    "sofii": "Sofia",
    "tallinn": "Tallinn",
    "ryga": "Riga",
    "rygi": "Riga",
    "rydze": "Riga",
    "wilno": "Vilnius",
    "wilna": "Vilnius",
    "wilnie": "Vilnius",
    "moskwa": "Moscow",
    "moskwy": "Moscow",
    "moskwie": "Moscow",
    "kijów": "Kyiv",
    "kijowa": "Kyiv",
    "kijowie": "Kyiv",
    # Asia
    "tokio": "Tokyo",
    "pekin": "Beijing",
    "pekinu": "Beijing",
    "pekinie": "Beijing",
    "szanghaj": "Shanghai",
    "szanghaju": "Shanghai",
    "hongkong": "Hong Kong",
    "hong kong": "Hong Kong",
    "seul": "Seoul",
    "seulu": "Seoul",
    "bangkok": "Bangkok",
    "bangkoku": "Bangkok",
    "singapur": "Singapore",
    "singapuru": "Singapore",
    "singapurze": "Singapore",
    "bali": "Bali",
    "dubaj": "Dubai",
    "dubaju": "Dubai",
    "dubai": "Dubai",
    "abu dhabi": "Abu Dhabi",
    "mumbaj": "Mumbai",
    "mumbaju": "Mumbai",
    "delhi": "Delhi",
    "nowe delhi": "New Delhi",
    "kair": "Cairo",
    "kairu": "Cairo",
    "kairze": "Cairo",
    "kapsztad": "Cape Town",
    "kapsztadu": "Cape Town",
    "nairobi": "Nairobi",
    "marrakesz": "Marrakech",
    "marrakeszu": "Marrakech",
    "marrakech": "Marrakech",
    "casablanca": "Casablanca",
    # Americas
    "nowy jork": "New York",
    "nowego jorku": "New York",
    "nowym jorku": "New York",
    "los angeles": "Los Angeles",
    "chicago": "Chicago",
    "miami": "Miami",
    "las vegas": "Las Vegas",
    "san francisco": "San Francisco",
    "toronto": "Toronto",
    "montreal": "Montreal",
    "vancouver": "Vancouver",
    "meksyk": "Mexico City",
    "meksyku": "Mexico City",
    "buenos aires": "Buenos Aires",
    "rio de janeiro": "Rio de Janeiro",
    "sao paulo": "São Paulo",
    "lima": "Lima",
    "bogota": "Bogotá",
    "bogotá": "Bogotá",
    # Australia / Oceania
    "sydney": "Sydney",
    "melbourne": "Melbourne",
    "brisbane": "Brisbane",
    "auckland": "Auckland",
}

# Districts misidentified as cities (e.g. "Praga" as Warsaw district instead of Prague)
KNOWN_DISTRICTS_NOT_CITIES = {
    "praga-północ",
    "praga-południe",
    "mokotów",
    "żoliborz",
    "wola",
    "ursynów",
    "targówek",
    "bemowo",
    "ochota",
    "śródmieście",
    "bielany",
    "wilanów",
    "białołęka",
    "rembertów",
    "wesoła",
    "wawer",
    "ursus",
    "włochy",
    "bairro alto",
    "alfama",
    "belém",
    "chiado",
    "baixa",
    "mouraria",
}

app = FastAPI(title="Horyzonty API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── WebSocket node sets (module-level — immutable, evaluated once) ───────────
_STREAMING_NODES: frozenset[str] = frozenset(
    {"Planner", "Refine", "Justify", "Attractions", "GraphQuery", "OffTopic"}
)
_KNOWN_NODES: frozenset[str] = frozenset(
    {
        "IntentClassifier",
        "Researcher",
        "Booking",
        "Planner",
        "Refine",
        "FlightSearch",
        "HotelSearch",
        "Attractions",
        "Justify",
        "GraphQuery",
        "Weather",
        "OffTopic",
    }
)

# ── Default session values (single source of truth for init and reset) ───────
_DEFAULT_SESSION: dict = {
    "conversation_history": [],
    "current_plan": "",
    "city": "Lisbon",
    "budget": 2000.0,
    "duration": 3,
    "departure_date": "",
}


def _sync_session_from_output(session: dict, output: dict) -> None:
    """Updates mutable session state from a completed node's output dict (in-place)."""
    updated_plan = output.get("current_plan", "")
    updated_history = output.get("conversation_history", [])
    if updated_plan:
        session["current_plan"] = updated_plan
    if updated_history:
        session["conversation_history"] = updated_history


async def extract_city(user_msg: str) -> str | None:
    """
    Extracts the travel destination city from a user message.
    Step 1: deterministic dictionary lookup (longest key first, word-boundary match).
    Step 2: LLM fallback with anti-hallucination prompt (async — does not block event loop).
    """
    msg_lower = user_msg.lower().strip()

    # Check longest keys first so "nowy jork" matches before "york"
    for pl_name in sorted(POLISH_TO_ENGLISH_CITIES, key=len, reverse=True):
        # Word-boundary pattern prevents "hamburg" matching inside "hamburger"
        pattern = r"(?<![a-ząćęłńóśźż])" + re.escape(pl_name) + r"(?![a-ząćęłńóśźż])"
        if re.search(pattern, msg_lower):
            en_name = POLISH_TO_ENGLISH_CITIES[pl_name]
            if pl_name in KNOWN_DISTRICTS_NOT_CITIES:
                print(f"⚠️ '{pl_name}' is a district, not a city — ignoring")
                continue
            print(f"🏙️ Dictionary: '{pl_name}' → '{en_name}'")
            return en_name

    # Also try direct English city names (e.g. "Lisbon", "Prague")
    english_cities_lower = {v.lower(): v for v in POLISH_TO_ENGLISH_CITIES.values()}
    for en_lower, en_proper in english_cities_lower.items():
        if re.search(r"(?<!\w)" + re.escape(en_lower) + r"(?!\w)", msg_lower):
            print(f"🏙️ English name matched: '{en_proper}'")
            return en_proper

    # LLM fallback — async so it doesn't block the WebSocket event loop
    prompt = f"""You are a city name extractor. Extract ONLY the travel DESTINATION CITY from the message below.

CRITICAL RULES:
- Return ONLY the city name in English (e.g. "Prague", "Paris", "Lisbon")
- "Praga" in Polish = "Prague" (capital of Czech Republic) — NOT a Warsaw district
- Do NOT return district/neighbourhood names (Bairro Alto, Alfama, Mokotów, etc.)
- Do NOT return region names (Alentejo, Tuscany, etc.) unless asked
- Do NOT add any explanation, punctuation or extra words
- If no city is mentioned, return: unknown

Examples:
- "zaplanuj wyjazd do Pragi" → Prague
- "let's go to Barcelona for 3 days" → Barcelona
- "chcę pojechać do nowego jorku" → New York
- "wycieczka do Marrakeszu" → Marrakech
- "co zwiedzić w centrum" → unknown

Message: "{user_msg}"
City:"""

    try:
        response = await get_llm().ainvoke(prompt)  # ← non-blocking
        city = response.content.strip().strip('"').strip("'").strip(".")
        if city.lower() != "unknown" and len(city.split()) <= 4 and len(city) > 1:
            city_lower = city.lower()
            if city_lower in POLISH_TO_ENGLISH_CITIES:
                city = POLISH_TO_ENGLISH_CITIES[city_lower]
            if city_lower not in KNOWN_DISTRICTS_NOT_CITIES:
                print(f"🏙️ LLM extracted city: '{city}'")
                return city
    except Exception as e:
        print(f"⚠️ City extraction error: {e}")

    print("🏙️ Could not extract city — no change")
    return None


_SUMMARY_TRIGGER = 10
_MESSAGES_TO_COMPRESS = 8


async def _maybe_summarise_history(history: list) -> list:
    """
    Compresses the oldest _MESSAGES_TO_COMPRESS messages into a single summary
    once conversation history exceeds _SUMMARY_TRIGGER entries.
    Keeps recent messages intact; silently skips on LLM failure.
    Async — does not block the WebSocket event loop.
    """
    if len(history) < _SUMMARY_TRIGGER:
        return history

    to_compress = history[:_MESSAGES_TO_COMPRESS]
    to_keep = history[_MESSAGES_TO_COMPRESS:]

    transcript = "\n".join(f"{m['role'].upper()}: {m['content'][:300]}" for m in to_compress)

    prompt = f"""Summarise this travel assistant conversation into 3–5 concise bullet points.
Focus on: destination city, budget, trip length, user preferences, confirmed bookings or plans.
This summary replaces the original messages to save context — be specific and compact.

Conversation:
{transcript}

Summary (bullet points):"""

    try:
        summary_text = str((await get_llm().ainvoke(prompt)).content).strip()  # ← non-blocking
        print(f"📝 History summarised: {_MESSAGES_TO_COMPRESS} messages → 1 summary entry")
    except Exception as e:
        print(f"⚠️ Summarisation failed ({e}) — keeping original history")
        return history

    summary_entry = {
        "role": "system",
        "content": f"[Earlier conversation compressed]\n{summary_text}",
    }
    return [summary_entry] + to_keep


# ── WebSocket node event handlers ────────────────────────────────────────────
# Each handler owns exactly one node's on_chain_end logic, keeping the main
# event loop short and easy to follow.


async def _on_intent_classifier(output: dict, city: str, websocket: WebSocket) -> None:
    """Sends a progress message and switches the UI mode after intent classification."""
    intent = output.get("intent", "new_trip")
    progress_msg = (
        "✏️ Got it, modifying your plan..."
        if intent == "refine"
        else f"🔍 Searching for information about **{city}**..."
    )
    await websocket.send_json({"type": "response", "content": progress_msg})
    await websocket.send_json({"type": "mode_update", "mode": intent, "city": city})


async def _on_researcher(output: dict, websocket: WebSocket) -> None:
    """Forwards found attractions and RAG source excerpts to the frontend."""
    rd = output.get("research_data", {})
    attractions_str = ", ".join(rd.get("attractions", []))
    rag_sources = rd.get("rag_sources", [])
    context_snippet = rd.get("context", "")[:150] + "..." if rd.get("context") else ""
    await websocket.send_json(
        {
            "type": "response",
            "content": f"📚 Found attractions: {attractions_str}",
            "sources": rag_sources
            or [f"Neo4j Graph: {attractions_str}", f"RAG: {context_snippet}"],
        }
    )


async def _on_booking(output: dict, city: str, budget: float, websocket: WebSocket) -> str:
    """
    Handles Booking node output: sends flight/hotel summary to the frontend.
    Returns a budget-banner markdown string (may be empty) for the Planner prefix.
    """
    booking_data = output.get("flights_hotels", {})
    all_flights = booking_data.get("all_flights", [])
    selected = booking_data.get("flight_info", {})
    hotel = booking_data.get("hotel_info", {})

    pending_banner = ""
    if booking_data.get("budget_exceeded"):
        cheapest = booking_data.get("cheapest_possible", 0)
        gap = booking_data.get("budget_gap", 0)
        pending_banner = (
            f"> ⚠️ **Budget Alert** — The cheapest available option "
            f"costs **{int(cheapest):,} PLN**, which is **{int(gap):,} PLN over your budget** "
            f"of {int(budget):,} PLN.\n"
            f"> The plan below uses the most affordable option found.\n\n"
        )
    elif booking_data.get("budget_tight"):
        remaining = booking_data.get("remaining_budget", 0)
        pending_banner = (
            f"> 💡 **Heads up** — After flights and hotel you have only "
            f"**{max(0, int(remaining)):,} PLN** left for food and activities.\n\n"
        )

    if "error" not in booking_data and all_flights:
        flights_list = "\n".join([f"  ✈️ {f['airline']} — {f['price']} PLN" for f in all_flights])
        await websocket.send_json(
            {
                "type": "response",
                "content": (
                    "Planning estimates only; demo/generated entries are unverified. No booking is made.\n\n"
                    f"**Available flights WAW → {city}:**\n{flights_list}\n\n"
                    f"✅ Selected: **{selected.get('airline')}** for **{selected.get('price')} PLN**\n"
                    f"🏨 Hotel: **{hotel.get('name')}** for **{hotel.get('price')} PLN/night**"
                ),
            }
        )
        await websocket.send_json(
            {
                "type": "state_update",
                "state": {
                    "flights": [
                        {
                            "airline": f["airline"],
                            "price": f["price"],
                            "booking_url": f.get("booking_url", ""),
                        }
                        for f in all_flights
                    ],
                    "selected_hotel": hotel,
                    "budget": budget,
                    "destination": city,
                },
            }
        )
    return pending_banner


async def _on_streaming_node_end(
    output: dict, session: dict, stream_bubble_open: bool, websocket: WebSocket
) -> None:
    """
    Finalizes a streaming node:
    - If the bubble is open (tokens were streamed) → sends stream_end.
    - Otherwise → sends a plain response (no-LLM fallback path, e.g. GraphQuery error).
    """
    _sync_session_from_output(session, output)
    final_text = output.get("final_plan", "")
    rag_sources = output.get("research_data", {}).get("rag_sources", [])
    default_sources = ["Llama 3.2 + Neo4j + RAG"]

    if stream_bubble_open:
        await websocket.send_json(
            {"type": "stream_end", "content": final_text, "sources": rag_sources or default_sources}
        )
    else:
        await websocket.send_json(
            {
                "type": "response",
                "content": final_text,
                "sources": rag_sources or default_sources,
            }
        )


async def _on_weather(output: dict, city: str, session: dict, websocket: WebSocket) -> None:
    """Sends the weather forecast state update, then the formatted forecast message."""
    weather = output.get("weather_data", {})
    if weather and weather.get("forecast"):
        await websocket.send_json(
            {
                "type": "state_update",
                "state": {
                    "weather_forecast": weather["forecast"][:5],
                    "weather_source": weather.get("source", "unknown"),
                    "destination": city,
                },
            }
        )
    _sync_session_from_output(session, output)
    await websocket.send_json(
        {
            "type": "response",
            "content": output.get("final_plan", ""),
            "sources": output.get("research_data", {}).get("rag_sources", []) or ["OpenWeatherMap"],
        }
    )


async def _on_flight_search(
    output: dict, city: str, budget: float, session: dict, websocket: WebSocket
) -> None:
    """Sends flight list state update and the final message for FlightSearch node."""
    fh = output.get("flights_hotels", {})
    flights_data = fh.get("flights_data", [])
    if flights_data:
        await websocket.send_json(
            {
                "type": "state_update",
                "state": {
                    "flights_list": [
                        {
                            "airline": f["airline"],
                            "price": f["price"],
                            "departure": f.get("departure", ""),
                            "arrival": f.get("arrival", ""),
                            "duration": f.get("duration", ""),
                            "source": f.get("source", ""),
                            "booking_url": f.get("booking_url", ""),
                        }
                        for f in flights_data[:5]
                    ],
                    "budget": budget,
                    "destination": city,
                },
            }
        )
    _sync_session_from_output(session, output)
    await websocket.send_json(
        {"type": "response", "content": output.get("final_plan", ""), "sources": []}
    )


async def _on_hotel_search(
    output: dict, city: str, budget: float, session: dict, websocket: WebSocket
) -> None:
    """Sends hotel list state update and the final message for HotelSearch node."""
    fh = output.get("flights_hotels", {})
    hotels_data = fh.get("hotels_data", [])
    if hotels_data:
        await websocket.send_json(
            {
                "type": "state_update",
                "state": {"hotels_list": hotels_data[:5], "budget": budget, "destination": city},
            }
        )
    _sync_session_from_output(session, output)
    await websocket.send_json(
        {"type": "response", "content": output.get("final_plan", ""), "sources": []}
    )


# ── WebSocket endpoint ────────────────────────────────────────────────────────


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    origin = websocket.headers.get("origin")
    if origin and origin.rstrip("/") not in settings.allowed_origins:
        await websocket.close(code=1008)
        return
    await websocket.accept()
    print("✅ WebSocket connected")

    session = {**_DEFAULT_SESSION, "conversation_history": []}

    try:
        while True:
            data_text = await websocket.receive_text()

            try:
                if len(data_text.encode("utf-8")) > 16384:
                    raise ValueError("Message is too large")
                payload = ChatRequest.model_validate_json(data_text)
                if payload.type != "reset" and not payload.message:
                    raise ValueError("Message cannot be empty")
                request_data = payload.model_dump(mode="json")
            except (ValidationError, ValueError):
                await websocket.send_json(
                    {
                        "type": "error",
                        "content": "Invalid request. Use a message of 1–4000 characters and valid trip fields (1–30 days, budget 50–1,000,000 PLN, future date).",
                    }
                )
                continue

            if request_data.get("type") == "reset":
                session = {**_DEFAULT_SESSION, "conversation_history": []}
                print("🔄 Session reset")
                await websocket.send_json(
                    {
                        "type": "session_reset",
                        "content": "Session has been reset. You can start a new conversation!",
                    }
                )
                continue

            user_msg = payload.message
            user_msg_lower = user_msg.lower()
            options = payload.trip.model_dump(mode="json", exclude_none=True)
            if settings.mode == "demo":
                session.update(options)
                content = demo_plan(session["city"], session["budget"], session["duration"])
                await websocket.send_json(
                    {
                        "type": "state_update",
                        "state": {
                            "destination": session["city"],
                            "budget": session["budget"],
                            "duration": session["duration"],
                            "departure_date": session["departure_date"],
                        },
                    }
                )
                await websocket.send_json(
                    {
                        "type": "response",
                        "content": content,
                        "sources": ["Built-in illustrative demo"],
                    }
                )
                await websocket.send_json({"type": "done"})
                continue

            try:
                app_graph = await get_graph()
            except Exception:
                logger.exception("AI initialization failed")
                await websocket.send_json(
                    {
                        "type": "error",
                        "content": "AI setup is incomplete. Check .env, Neo4j, Ollama models and server logs. You can use APP_MODE=demo meanwhile.",
                    }
                )
                continue

            new_city = options.get("city") or await extract_city(user_msg_lower)
            new_budget = (
                options.get("budget") if "budget" in options else extract_budget(user_msg_lower)
            )
            new_duration = (
                options.get("duration")
                if "duration" in options
                else extract_duration(user_msg_lower)
            )
            new_date = options.get("departure_date") or extract_date(user_msg)
            for key, value in [
                ("city", new_city),
                ("budget", new_budget),
                ("duration", new_duration),
                ("departure_date", new_date),
            ]:
                if value is not None:
                    session[key] = value
            session["conversation_history"].append({"role": "user", "content": user_msg})
            session["conversation_history"] = session["conversation_history"][-20:]

            city = session["city"]
            budget = session["budget"]
            duration = session["duration"]
            departure_date = session["departure_date"]

            print(
                f"🏙️ City: {city}, Budget: {budget}, Days: {duration}, Date: {departure_date or 'not set'}"
            )
            print(
                f"📜 History: {len(session['conversation_history'])} messages, Plan: {'YES' if session['current_plan'] else 'NONE'}"
            )

            initial_state = {
                "messages": [],
                "city": city,
                "budget": budget,
                "duration": duration,
                "departure_date": departure_date,
                "user_message": user_msg,
                "conversation_history": session["conversation_history"],
                "current_plan": session["current_plan"],
                "intent": "",
                "research_data": {},
                "flights_hotels": {},
                "weather_data": {},
                "final_plan": "",
            }

            await websocket.send_json(
                {
                    "type": "state_update",
                    "state": {
                        "destination": city,
                        "budget": f"{budget} PLN",
                        "duration": duration,
                        "departure_date": departure_date or None,
                    },
                }
            )

            print("🚀 Starting orchestration...")

            _pending_banner = ""  # budget banner shown before Planner starts streaming
            _had_stream_tokens = False  # True once first LLM token arrives for current node
            _stream_bubble_open = False  # True after stream_start has been sent

            try:
                async with asyncio.timeout(300):
                    async for event in app_graph.astream_events(initial_state, version="v2"):
                        kind = event.get("event", "")
                        node = event.get("metadata", {}).get("langgraph_node", "")

                        if not node or node not in _KNOWN_NODES:
                            continue

                        # ── Token streaming (any node in _STREAMING_NODES) ─────────────
                        if kind == "on_chat_model_stream" and node in _STREAMING_NODES:
                            chunk = event["data"].get("chunk")
                            if chunk and hasattr(chunk, "content") and chunk.content:
                                if not _stream_bubble_open:
                                    # ── LAZY stream_start: open the bubble only on the FIRST token.
                                    # Avoids an empty blinking cursor while Neo4j / Cypher / Chroma
                                    # pre-processing runs (can take 10-30 s on slow hardware).
                                    # Also avoids duplicate bubbles if on_chain_start fires multiple
                                    # times for the same node (LangGraph internal chain nesting).
                                    _stream_bubble_open = True
                                    _had_stream_tokens = True
                                    prefix = _pending_banner if node == "Planner" else ""
                                    _pending_banner = ""
                                    print(f"  🌊 [{node}] first token — opening stream bubble")
                                    await websocket.send_json(
                                        {
                                            "type": "stream_start",
                                            "node": node,
                                            "prefix": prefix,
                                        }
                                    )
                                await websocket.send_json(
                                    {
                                        "type": "stream_chunk",
                                        "content": chunk.content,
                                    }
                                )
                            continue

                        # ── Node start for streaming nodes — reset flags only ──────────
                        if (
                            kind == "on_chain_start"
                            and event.get("name") == node
                            and node in _STREAMING_NODES
                        ):
                            # Don't open the bubble here; wait for the first token above.
                            # Reset per-node flags so multiple streaming nodes in a single
                            # request don't bleed state into each other.
                            _had_stream_tokens = False
                            _stream_bubble_open = False
                            continue

                        # ── Only process node completions from here ────────────────────
                        if kind != "on_chain_end" or event.get("name") != node:
                            continue

                        output = event.get("data", {}).get("output", {})
                        if not isinstance(output, dict):
                            continue

                        print(f"  📊 Node: [{node}]")

                        if node == "IntentClassifier":
                            await _on_intent_classifier(output, city, websocket)

                        elif node == "Researcher":
                            await _on_researcher(output, websocket)

                        elif node == "Booking":
                            _pending_banner = await _on_booking(output, city, budget, websocket)

                        elif node in _STREAMING_NODES:
                            await _on_streaming_node_end(
                                output, session, _stream_bubble_open, websocket
                            )

                        elif node == "Weather":
                            await _on_weather(output, city, session, websocket)

                        elif node == "FlightSearch":
                            await _on_flight_search(output, city, budget, session, websocket)

                        elif node == "HotelSearch":
                            await _on_hotel_search(output, city, budget, session, websocket)

                    print("✅ Orchestration complete")
                    session["conversation_history"] = await _maybe_summarise_history(  # ← async
                        session["conversation_history"]
                    )
                await websocket.send_json({"type": "done"})
            except WebSocketDisconnect:
                raise
            except Exception:
                logger.exception("Travel request failed")
                await websocket.send_json(
                    {
                        "type": "error",
                        "content": "The request could not finish. Check the local services and try again. Details are in the server logs.",
                    }
                )

    except WebSocketDisconnect:
        print("❌ Client disconnected.")
    except Exception as e:
        print(f"❌ ERROR: {type(e).__name__}: {str(e)}")
        import traceback

        traceback.print_exc()
        try:
            await websocket.send_json(
                {
                    "type": "response",
                    "content": "The connection encountered an error. Reconnect and try again.",
                }
            )
        except Exception:
            pass


@app.get("/health")
def health():
    """Liveness only; external dependencies are deliberately not contacted."""
    return {"status": "ok", "mode": settings.mode, "version": "0.2.0"}


@app.get("/api/config")
def public_config():
    return {"mode": settings.mode, "max_days": 30, "currency": "PLN"}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")

if __name__ == "__main__":
    print(f"Horyzonty ({settings.mode}): http://{settings.host}:{settings.port}")
    uvicorn.run("api:app", host=settings.host, port=settings.port, ws_max_size=16384)
