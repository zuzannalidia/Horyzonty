from datetime import date
import math
import pytest
from pydantic import ValidationError
from budget import estimate_cost
from graph_queries import parse_filters
from request_parsing import extract_budget, extract_duration, extract_date
from schemas import ChatRequest


@pytest.mark.parametrize(
    "text,expected",
    [
        ("3 days in Porto, 2 000 PLN", 2000),
        ("budżet: 1500,50 zł", 1500.5),
        ("budget 3000", 3000),
        ("on 2027-06-15 for 3 days", None),
        ("2 adults and 1 child", None),
        ("Flight number 1234", None),
        ("budget 12", None),
        ("max 2500", 2500),
    ],
)
def test_budget_extraction(text, expected):
    assert extract_budget(text) == expected


@pytest.mark.parametrize(
    "text,expected",
    [
        ("3 days", 3),
        ("2 nights", 3),
        ("2 tygodnie", 14),
        ("5 dni", 5),
        ("31 days", None),
        ("0 days", None),
    ],
)
def test_duration(text, expected):
    assert extract_duration(text) == expected


@pytest.mark.parametrize(
    "text,expected",
    [
        ("2027-06-15", "2027-06-15"),
        ("2026-01-01", None),
        ("10 June", "2027-06-10"),
        ("5 maja 2027", "2027-05-05"),
        ("June 10, 2027", "2027-06-10"),
        ("31 February", None),
        ("29 February", "2028-02-29"),
        ("2027-02-30", None),
    ],
)
def test_dates(text, expected):
    assert extract_date(text, today=date(2026, 12, 3)) == expected


def test_budget_counts_nights_not_days():
    assert estimate_cost(320, 180, 3, 2000)["total_cost"] == 680
    assert estimate_cost(320, 180, 1, 2000)["total_cost"] == 320
    assert estimate_cost(320, 180, 3, 600)["budget_gap"] == 80
    assert estimate_cost(320, 180, 3, 600)["budget_exceeded"] is True
    assert estimate_cost(0.1, 0.2, 2, 0.3)["remaining_budget"] == 0


@pytest.mark.parametrize("price", [-1, math.inf, math.nan])
def test_budget_rejects_bad_prices(price):
    with pytest.raises(ValueError):
        estimate_cost(price, 100, 2, 1000)


def test_filters_accept_data_not_queries():
    filters = parse_filters('```json\n{"category":"museum","free":true}\n```')
    assert filters.free is True
    assert filters.category == "museum"
    with pytest.raises(ValidationError):
        parse_filters('{"cypher":"MATCH (n) DETACH DELETE n"}')
    with pytest.raises(ValidationError):
        parse_filters('{"free":"false"}')


@pytest.mark.parametrize(
    "payload",
    [
        [],
        None,
        {"message": 23},
        {"message": "a" * 4001},
        {"message": "hello", "trip": {"duration": -1}},
        {"message": "hello", "trip": {"duration": 2.5}},
        {"message": "hello", "trip": {"budget": float("nan")}},
        {"message": "hello", "trip": {"city": "  "}},
        {"message": "hello", "trip": {"departure_date": "2020-01-01"}},
        {"type": "unknown"},
    ],
)
def test_request_validation(payload):
    with pytest.raises(ValidationError):
        ChatRequest.model_validate(payload)
