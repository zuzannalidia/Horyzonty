"""Deterministic UI preview. Never represents live travel inventory or model output."""

from budget import estimate_cost

SAMPLE_STOPS = {
    "lisbon": ["Alfama walk", "Belém area", "Riverside walk"],
    "porto": ["Ribeira walk", "Douro riverside", "City centre walk"],
    "algarve": ["Coastal walk", "Town centre visit", "Beach afternoon"],
}


def demo_plan(city: str, budget: float, duration: int) -> str:
    costs = estimate_cost(320, 180, duration, budget)
    activities = SAMPLE_STOPS.get(
        city.lower(), ["City orientation", "Local museum", "Neighbourhood walk"]
    )
    days = "\n\n".join(
        f"Day {day + 1} · {activities[day % len(activities)]}\n"
        "09:00 — Explore at your own pace.\n12:30 — Lunch break.\n"
        "14:00 — Leave time for a local visit.\n18:00 — Dinner and a relaxed evening."
        for day in range(duration)
    )
    return (
        f"DEMO ITINERARY · {city}\n"
        "This is a fixed example, not AI output or a verified travel recommendation. "
        "The demo uses your trip fields; free-text requests do not change this template.\n\n"
        f"{duration} days · {costs['nights']} nights · budget {budget:,.0f} PLN\n\n"
        f"{days}\n\nExample cost estimate (one adult)\n"
        f"One-way flight: 320 PLN\nHotel: 180 PLN × {costs['nights']} nights\n"
        f"Flight + hotel: {costs['total_cost']:,.0f} PLN\n"
        f"Remaining for food, transport and activities: {costs['remaining_budget']:,.0f} PLN\n"
        + ("This example exceeds your budget.\n" if costs["budget_exceeded"] else "")
        + "\nAll prices are illustrative. Return flight, transfers and meals are excluded. "
        "No booking is made. Switch APP_MODE to ai for the Ollama workflow."
    )
