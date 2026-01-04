"""Animated life path visualization showing person journeys over time."""

from dataclasses import dataclass
from datetime import UTC
from pathlib import Path

import folium
from folium.plugins.timeline import Timeline, TimelineSlider

from kaytree.graph import querying
from kaytree.graph.models import BirthFact, DeathFact, Graph, MarriageFact
from kaytree.visualization.geocoding import GeocodingCache


@dataclass
class LifeEvent:
  """A life event with location and time."""

  year: int
  lat: float
  lon: float
  event_type: str  # "birth", "marriage", "death"
  estimated: bool = False  # True if year/location was estimated


def _year_to_unix_ms(year: int) -> int:
  """Convert year to Unix milliseconds timestamp."""
  # Use Jan 1 of the year, calculate ms since epoch
  # For years before 1970, this will be negative but Timeline handles it
  from datetime import datetime

  dt = datetime(year, 1, 1, tzinfo=UTC)
  return int(dt.timestamp() * 1000)


def _extract_life_paths(
  graph: Graph, coords: dict[str, tuple[float, float] | None]
) -> list[tuple[str, str, list[LifeEvent]]]:
  """Extract life paths for persons, estimating missing birth/death.

  Returns list of (person_id, person_name, events) where events are sorted by year.
  Missing birth/death are estimated based on known events.
  """
  paths: list[tuple[str, str, list[LifeEvent]]] = []

  # Get all person IDs
  person_ids = set()
  for source in graph.sources:
    person_ids.update(source.role_map.values())

  for person_id in person_ids:
    names = querying.person_names(graph, person_id)
    name = str(names[0]) if names else person_id

    # Collect events by type (only keep first of each type)
    raw_events: dict[str, LifeEvent] = {}

    for fact in querying.person_facts(graph, person_id):
      if isinstance(fact, BirthFact) and fact.value.place and fact.value.date:
        coord = coords.get(fact.value.place)
        if coord and "birth" not in raw_events:
          raw_events["birth"] = LifeEvent(fact.value.date.year, coord[0], coord[1], "birth")

      elif isinstance(fact, MarriageFact) and fact.value.place and fact.value.date:
        coord = coords.get(fact.value.place)
        if coord and "marriage" not in raw_events:
          raw_events["marriage"] = LifeEvent(fact.value.date.year, coord[0], coord[1], "marriage")

      elif isinstance(fact, DeathFact) and fact.value.place and fact.value.date:
        coord = coords.get(fact.value.place)
        if coord and "death" not in raw_events:
          raw_events["death"] = LifeEvent(fact.value.date.year, coord[0], coord[1], "death")

    # Skip if no events at all
    if not raw_events:
      continue

    # Estimate missing birth
    if "birth" not in raw_events:
      if "marriage" in raw_events:
        loc = raw_events["marriage"]
        raw_events["birth"] = LifeEvent(loc.year - 25, loc.lat, loc.lon, "birth", estimated=True)
      elif "death" in raw_events:
        loc = raw_events["death"]
        raw_events["birth"] = LifeEvent(loc.year - 70, loc.lat, loc.lon, "birth", estimated=True)

    # Estimate missing death (capped at 1992 to avoid future dates)
    if "death" not in raw_events and "birth" in raw_events:
      loc = raw_events.get("marriage") or raw_events["birth"]
      birth_year = raw_events["birth"].year
      est_death_year = min(birth_year + 70, 1992)
      raw_events["death"] = LifeEvent(est_death_year, loc.lat, loc.lon, "death", estimated=True)

    # Convert to sorted list
    events = sorted(raw_events.values(), key=lambda e: e.year)
    paths.append((person_id, name, events))

  return paths


def render_life_paths(graph: Graph, output_path: Path, cache_dir: Path | None = None) -> None:
  """Render animated map showing life journeys.

  Each person with multiple locations is shown as a line that animates
  from birth -> marriage -> death as the timeline plays.
  Uses the Timeline plugin which handles historical dates properly.
  """
  from kaytree.visualization.geocoding import DEFAULT_CACHE_DIR

  # Get all unique places from graph
  all_places: set[str] = set()
  for source in graph.sources:
    for person_id in source.role_map.values():
      all_places.update(querying.person_places(graph, person_id))

  # Geocode places
  geocoder = GeocodingCache(cache_dir or DEFAULT_CACHE_DIR)
  print(f"Geocoding {len(all_places)} places...")
  coords = geocoder.geocode_all(list(all_places))

  # Extract life paths
  life_paths = _extract_life_paths(graph, coords)
  print(f"Found {len(life_paths)} persons with located events")

  if not life_paths:
    print("No life paths to display (need persons with located events)")
    return

  # Get year range
  all_years = [e.year for _, _, events in life_paths for e in events]
  min_year, max_year = min(all_years), max(all_years)
  print(f"Year range: {min_year} - {max_year}")

  # Calculate map center
  all_coords = [(e.lat, e.lon) for _, _, events in life_paths for e in events]
  avg_lat = sum(c[0] for c in all_coords) / len(all_coords)
  avg_lon = sum(c[1] for c in all_coords) / len(all_coords)

  # Create map
  m = folium.Map(location=[avg_lat, avg_lon], zoom_start=9)

  # Aggregate by location and year to count people at each spot
  # Structure: {(lat, lon): {year: [names]}}
  from collections import defaultdict

  location_year_people: dict[tuple[float, float], dict[int, list[str]]] = defaultdict(lambda: defaultdict(list))

  for _person_id, name, events in life_paths:
    last_event = events[-1]
    end_year = last_event.year + 70 if len(events) == 1 and last_event.event_type == "birth" else last_event.year + 2

    for i, event in enumerate(events):
      next_year = events[i + 1].year if i + 1 < len(events) else end_year
      loc = (round(event.lat, 4), round(event.lon, 4))  # Round to group nearby

      for year in range(event.year, next_year + 1):
        location_year_people[loc][year].append(name)

  # Create features: one marker per location per year, sized by count
  features = []
  for (lat, lon), year_people in location_year_people.items():
    # Group consecutive years with same count into ranges
    sorted_years = sorted(year_people.keys())
    if not sorted_years:
      continue

    i = 0
    while i < len(sorted_years):
      start_year = sorted_years[i]
      names = year_people[start_year]
      count = len(names)

      # Extend while count stays the same
      end_year = start_year
      while i + 1 < len(sorted_years) and len(year_people[sorted_years[i + 1]]) == count:
        i += 1
        end_year = sorted_years[i]

      features.append(
        {
          "type": "Feature",
          "geometry": {
            "type": "Point",
            "coordinates": [lon, lat],
          },
          "properties": {
            "start": _year_to_unix_ms(start_year),
            "end": _year_to_unix_ms(end_year + 1),
            "count": count,
            "names": ", ".join(names[:5]) + (f" +{count - 5} more" if count > 5 else ""),
          },
        }
      )
      i += 1

  geojson_data = {"type": "FeatureCollection", "features": features}

  # Create Timeline with simple single-color styling
  from folium.utilities import JsCode

  style_function = JsCode("""
    function(data) {
      var count = data.properties.count || 1;
      var radius = 4 + Math.sqrt(count) * 4;  // Grows with sqrt of count
      return {
        radius: radius,
        fillColor: '#3498db',
        color: '#2980b9',
        weight: 2,
        opacity: 1,
        fillOpacity: 0.7
      };
    }
  """)

  timeline = Timeline(
    geojson_data,
    style=style_function,
    point_to_layer=JsCode("""
      function(data, latlng) {
        return L.circleMarker(latlng);
      }
    """),
  ).add_to(m)

  # Add popup to show count and names
  folium.GeoJsonPopup(fields=["count", "names"], labels=True).add_to(timeline)

  # Add timeline slider control
  TimelineSlider(
    auto_play=False,
    show_ticks=True,
    enable_keyboard_controls=True,
    playback_duration=30000,  # 30 seconds for full playback
  ).add_timelines(timeline).add_to(m)

  # Add info box
  info_html = f"""
  <div style="position: fixed; bottom: 50px; left: 50px; z-index: 1000; background: white;
              padding: 10px; border: 2px solid grey; border-radius: 5px; font-size: 12px;">
    <b>Life Journeys</b><br>
    {len(life_paths)} persons<br>
    {min_year} - {max_year}<br>
    <br>
    Each dot = one person's location
  </div>
  """
  m.get_root().html.add_child(folium.Element(info_html))

  # Save map
  output_path.parent.mkdir(parents=True, exist_ok=True)
  m.save(str(output_path))
  print(f"Map saved to {output_path}")
