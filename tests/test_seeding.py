from flights import add_flight
from setup_graph import TravelGraph


class Result:
    def consume(self):
        pass


class FakeDriver:
    def __init__(self):
        self.flights = {}
        self.queries = []
        self.closed = False

    def session(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def close(self):
        self.closed = True

    def run(self, query, **params):
        self.queries.append(query)
        if "id" in params:
            self.flights[params["id"]] = params
        return Result()


def test_same_flight_updates_price_without_duplicate_and_preserves_driver():
    driver = FakeDriver()
    add_flight("WAW", "Lisbon", "Example Air", 320, driver=driver)
    add_flight("WAW", "Lisbon", "Example Air", 400, driver=driver)
    add_flight("WAW", "Porto", "Example Air", 400, driver=driver)
    assert len(driver.flights) == 2
    assert all(f["price"] == 400 for f in driver.flights.values())
    assert not driver.closed
    assert all("MERGE (f:Flight" in q for q in driver.queries)


def test_setup_never_clears_database():
    graph = TravelGraph.__new__(TravelGraph)
    graph.driver = FakeDriver()
    graph.create_base_data()
    assert not any("DELETE" in q for q in graph.driver.queries)
    assert any("CONSTRAINT" in q for q in graph.driver.queries)
    assert any("MERGE (c:City" in q for q in graph.driver.queries)
