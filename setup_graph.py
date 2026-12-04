import sys

# ── Windows compatibility ─────────────────────────────────────────────────────
if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from neo4j import GraphDatabase


class TravelGraph:
    def __init__(self, uri, user, password):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def create_base_data(self):
        """Creates the base city structure and relationships"""
        with self.driver.session() as session:
            for label, fields in [
                ("City", "n.name"),
                ("Flight", "n.id"),
                ("Hotel", "(n.city, n.name)"),
                ("Attraction", "(n.city, n.name)"),
                ("Neighbourhood", "(n.city, n.name)"),
            ]:
                session.run(
                    f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{label}) REQUIRE {fields} IS UNIQUE"
                ).consume()

            # Create city nodes
            cities = [
                "Lisbon",
                "Porto",
                "Barcelona",  # Portugal and Spain
                "Prague",
                "Vienna",
                "Krakow",  # Central Europe
                "Rome",
                "Milan",
                "Florence",  # Italy
                "Paris",
                "Amsterdam",  # Western Europe
            ]
            for city in cities:
                session.run("MERGE (c:City {name: $name})", name=city).consume()

            print("✅ Cities created:", cities)


# Settings
from config import settings

URI = settings.neo4j_uri
USER = settings.neo4j_user
PASSWORD = settings.neo4j_password

if __name__ == "__main__":
    settings.require_database()
    graph = TravelGraph(URI, USER, PASSWORD)
    try:
        graph.create_base_data()
    finally:
        graph.close()
    print("✅ Base graph structure ready!")
