"""Deterministic cost calculation shared by the demo and AI itinerary."""

from decimal import Decimal


def estimate_cost(flight_price: float, hotel_price: float, days: int, budget: float) -> dict:
    if not 1 <= days <= 30:
        raise ValueError("Trip length must be 1–30 days")
    flight, hotel, available = map(
        lambda value: Decimal(str(value)), (flight_price, hotel_price, budget)
    )
    if any(not value.is_finite() or value < 0 for value in (flight, hotel, available)):
        raise ValueError("Costs and budget must be finite and non-negative")
    nights = max(0, days - 1)
    total = flight + hotel * nights
    remaining = available - total
    return {
        "nights": nights,
        "total_cost": float(total),
        "remaining_budget": float(remaining),
        "budget_exceeded": remaining < 0,
        "budget_tight": 0 <= remaining < 100,
        "budget_gap": float(max(Decimal(0), -remaining)),
        "cheapest_possible": float(total),
    }
