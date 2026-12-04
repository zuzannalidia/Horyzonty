import sys

# ── Windows compatibility ─────────────────────────────────────────────────────
if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from neo4j import GraphDatabase

# --- CONFIGURATION ---
from config import settings, create_driver

NEO4J_URI = settings.neo4j_uri
NEO4J_USER = settings.neo4j_user
NEO4J_PW = settings.neo4j_password


def add_flight(from_city, to_city, airline, price, date=None, *, driver=None):
    """Upsert illustrative prices; these are not date-specific flight offers."""
    from hashlib import sha256
    from decimal import Decimal

    value = Decimal(str(price))
    if not value.is_finite() or value < 0:
        raise ValueError("Price must be finite and non-negative")
    identity = sha256(f"{from_city}|{to_city}|{airline}|{date or 'demo'}".encode()).hexdigest()
    owned = driver is None
    driver = driver or create_driver()
    try:
        with driver.session() as session:
            session.run(
                """
                MERGE (c:City {name: $to_city})
                MERGE (f:Flight {id: $id})
                SET f.origin = $origin, f.airline = $airline, f.price = $price,
                    f.date = $date, f.source = 'demo', f.currency = 'PLN'
                MERGE (f)-[:FLIES_TO]->(c)
            """,
                id=identity,
                origin=from_city,
                to_city=to_city,
                airline=airline,
                price=float(value),
                date=date,
            ).consume()
    finally:
        if owned:
            driver.close()


def sync_flights():
    """Seeds the graph with flights at various prices"""

    print("✈️ Seeding graph with flights...")

    flights = [
        # WAW -> Lisbon
        ("WAW", "Lisbon", "LOT Polish Airlines", 550),
        ("WAW", "Lisbon", "TAP Portugal", 680),
        ("WAW", "Lisbon", "Ryanair", 320),
        # WAW -> Porto
        ("WAW", "Porto", "TAP Portugal", 620),
        ("WAW", "Porto", "LOT Polish Airlines", 600),
        ("WAW", "Porto", "Ryanair", 350),
        # WAW -> Barcelona
        ("WAW", "Barcelona", "Vueling", 450),
        ("WAW", "Barcelona", "Ryanair", 320),
        ("WAW", "Barcelona", "LOT Polish Airlines", 680),
        # WAW -> Prague
        ("WAW", "Prague", "LOT Polish Airlines", 280),
        ("WAW", "Prague", "Czech Airlines", 320),
        ("WAW", "Prague", "Ryanair", 180),
        # WAW -> Vienna
        ("WAW", "Vienna", "LOT Polish Airlines", 350),
        ("WAW", "Vienna", "Austrian Airlines", 380),
        ("WAW", "Vienna", "Wizz Air", 240),
        # WAW -> Krakow (domestic!)
        ("WAW", "Krakow", "LOT Polish Airlines", 150),
        ("WAW", "Krakow", "Wizz Air", 80),
        ("WAW", "Krakow", "Ryanair", 120),
        # WAW -> Rome
        ("WAW", "Rome", "Alitalia", 480),
        ("WAW", "Rome", "LOT Polish Airlines", 550),
        ("WAW", "Rome", "Ryanair", 380),
        # WAW -> Milan
        ("WAW", "Milan", "Alitalia", 450),
        ("WAW", "Milan", "Lufthansa", 520),
        ("WAW", "Milan", "Ryanair", 320),
        # WAW -> Florence
        ("WAW", "Florence", "Alitalia", 480),
        ("WAW", "Florence", "LOT Polish Airlines", 580),
        ("WAW", "Florence", "Ryanair", 400),
        # WAW -> Paris
        ("WAW", "Paris", "LOT Polish Airlines", 420),
        ("WAW", "Paris", "Air France", 480),
        ("WAW", "Paris", "Ryanair", 240),
        # WAW -> Amsterdam
        ("WAW", "Amsterdam", "KLM", 350),
        ("WAW", "Amsterdam", "LOT Polish Airlines", 380),
        ("WAW", "Amsterdam", "Ryanair", 200),
    ]

    with create_driver() as driver:
        for origin, destination, airline, price in flights:
            add_flight(origin, destination, airline, price, driver=driver)
            print(f"  {origin} → {destination}: {airline} ({price} PLN, demo)")

    print("✅ Flights seeded!")


if __name__ == "__main__":
    sync_flights()
    print("✅ Flights have been added to the graph!")
