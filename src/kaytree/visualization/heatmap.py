"""Heatmap visualization for family tree places."""

from dataclasses import dataclass
from pathlib import Path

import folium
from folium.plugins import HeatMap

from kaytree.graph import querying
from kaytree.graph.models import BirthFact, DeathFact, EventType, Graph, MarriageFact
from kaytree.visualization.geocoding import GeocodingCache


@dataclass
class MapEvent:
  """An event to display on the map."""

  event_type: EventType
  person_name: str
  year: int | None
  place: str


def _extract_events(graph: Graph) -> list[MapEvent]:
  """Extract all events as a flat list, deduplicated per person."""
  events: list[MapEvent] = []
  seen: set[tuple[str, EventType, str]] = set()  # (person_name, event_type, place)

  # Get all person IDs from the graph
  person_ids = set()
  for source in graph.sources:
    person_ids.update(source.role_map.values())

  for person_id in person_ids:
    # Get person's display name
    names = querying.person_names(graph, person_id)
    name = str(names[0]) if names else person_id

    # Get all facts for this person
    for fact in querying.person_facts(graph, person_id):
      if isinstance(fact, BirthFact) and fact.value.place:
        key = (name, EventType.BIRTH, fact.value.place)
        if key not in seen:
          seen.add(key)
          events.append(
            MapEvent(EventType.BIRTH, name, fact.value.date.year if fact.value.date else None, fact.value.place)
          )

      elif isinstance(fact, DeathFact) and fact.value.place:
        key = (name, EventType.DEATH, fact.value.place)
        if key not in seen:
          seen.add(key)
          events.append(
            MapEvent(EventType.DEATH, name, fact.value.date.year if fact.value.date else None, fact.value.place)
          )

      elif isinstance(fact, MarriageFact) and fact.value.place:
        key = (name, EventType.MARRIAGE, fact.value.place)
        if key not in seen:
          seen.add(key)
          events.append(
            MapEvent(EventType.MARRIAGE, name, fact.value.date.year if fact.value.date else None, fact.value.place)
          )

  return events


def _get_year_range(events: list[MapEvent]) -> tuple[int, int]:
  """Get min and max years across all events."""
  years = [e.year for e in events if e.year]
  if not years:
    return (1900, 1900)
  return (min(years), max(years))


def render_heatmap(graph: Graph, output_path: Path, cache_dir: Path | None = None) -> None:
  """Render geographic heatmap showing birth/death/marriage places.

  Brighter areas indicate more events (births, marriages, deaths).
  """
  from kaytree.visualization.geocoding import DEFAULT_CACHE_DIR

  # Extract all events
  events = _extract_events(graph)

  if not events:
    print("No events found in graph")
    return

  # Get year range
  min_year, max_year = _get_year_range(events)
  print(f"Year range: {min_year} - {max_year}")

  # Get unique places and geocode them
  unique_places = list(set(e.place for e in events))
  geocoder = GeocodingCache(cache_dir or DEFAULT_CACHE_DIR)
  print(f"Geocoding {len(unique_places)} places...")
  coords = geocoder.geocode_all(unique_places)

  # Filter to events with valid coordinates
  valid_events = [(e, coords[e.place]) for e in events if coords.get(e.place)]
  print(f"Found coordinates for {len(set(e.place for e, _ in valid_events))} / {len(unique_places)} places")
  print(f"Total events: {len(valid_events)}")

  if not valid_events:
    print("No events could be geocoded")
    return

  # Calculate map center
  all_coords = [c for c in coords.values() if c]
  avg_lat = sum(c[0] for c in all_coords) / len(all_coords)
  avg_lon = sum(c[1] for c in all_coords) / len(all_coords)

  # Create map
  m = folium.Map(location=[avg_lat, avg_lon], zoom_start=9)

  # Add static heatmap
  heat_data = [[lat, lon, 1.0] for _, (lat, lon) in valid_events]
  HeatMap(heat_data, radius=20, blur=15, max_zoom=13).add_to(m)

  # Add info box
  info_html = f"""
  <div style="position: fixed; bottom: 50px; left: 50px; z-index: 1000; background: white;
              padding: 10px; border: 2px solid grey; border-radius: 5px; font-size: 12px;">
    <b>Family Tree Events</b><br>
    {len(valid_events)} events<br>
    {min_year} - {max_year}
  </div>
  """
  m.get_root().html.add_child(folium.Element(info_html))

  # Save map
  output_path.parent.mkdir(parents=True, exist_ok=True)
  m.save(str(output_path))
  print(f"Map saved to {output_path}")
