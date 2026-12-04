"""LLM output can select filters, but can never supply executable Cypher."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class AttractionFilters(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    category: (
        Literal[
            "gallery", "museum", "monument", "church", "park", "viewpoint", "landmark", "attraction"
        ]
        | None
    ) = None
    free: bool | None = None
    day: (
        Literal["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"] | None
    ) = None
    name: str | None = Field(default=None, max_length=100)
    neighbourhood: str | None = Field(default=None, max_length=100)
    near_to: str | None = Field(default=None, max_length=100)


ATTRACTION_QUERY = """
MATCH (a:Attraction)-[:LOCATED_IN]->(:City {name: $city})
WHERE ($category IS NULL OR a.category = $category)
  AND ($free IS NULL OR a.free = $free)
  AND ($day IS NULL OR $day IN a.open_days)
  AND ($name IS NULL OR toLower(a.name) CONTAINS toLower($name))
  AND ($neighbourhood IS NULL OR EXISTS {
    MATCH (a)-[:LOCATED_IN]->(nb:Neighbourhood)-[:PART_OF]->(:City {name: $city})
    WHERE toLower(nb.name) = toLower($neighbourhood)
  })
  AND ($near_to IS NULL OR EXISTS {
    MATCH (a)-[:LOCATED_IN]->(:Neighbourhood)-[:NEAR_TO]->(near:Neighbourhood)
          -[:PART_OF]->(:City {name: $city})
    WHERE toLower(near.name) = toLower($near_to)
  })
RETURN DISTINCT a.name AS name, a.description AS description,
       a.cost AS cost, a.free AS free, a.category AS category
ORDER BY a.name LIMIT 10
"""


def parse_filters(raw: str) -> AttractionFilters:
    text = raw.strip()
    if text.startswith("```") and text.endswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    return AttractionFilters.model_validate_json(text)
