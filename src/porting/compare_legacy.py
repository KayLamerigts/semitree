"""Compare our kaytree graph against legacy algorithm output."""

import json
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from kaytree.graph import models as graph_models
from kaytree.graph import querying, source_storage


@dataclass
class LegacyRecord:
  """A record from the legacy algorithm output."""

  legacy_code: str  # e.g., "FF", "FFF"
  event_type: str  # "birth", "death", "marriage", "personal"
  url: str | None  # openarchieven URL
  subjects: list[str]  # For marriage, this has both spouses


# Map event types to their primary roles (person is the main subject)
PRIMARY_ROLES_BY_EVENT: dict[graph_models.EventType, set[graph_models.Role]] = {
  graph_models.EventType.BIRTH: {graph_models.Role.CHILD},
  graph_models.EventType.DEATH: {graph_models.Role.DECEASED},
  graph_models.EventType.MARRIAGE: {graph_models.Role.HUSBAND, graph_models.Role.WIFE},
  graph_models.EventType.PERSONAL: {graph_models.Role.CHILD},
}


def build_path_map(graph: graph_models.Graph) -> dict[str, str]:
  """Build mapping from person IDs to legacy codes.

  Starts from init:self and traverses all ancestors,
  assigning codes like F, M, FF, FM, etc.

  Returns:
    Dict mapping person_id -> legacy_code
  """
  # Find init:self
  self_id = "init:self"

  # Check if init:self exists in the graph
  all_person_ids: set[str] = set()
  for source in graph.sources:
    all_person_ids.update(source.role_map.values())

  if self_id not in all_person_ids:
    raise ValueError(f"Could not find {self_id} in graph")

  path_map: dict[str, str] = {self_id: "self"}

  # BFS from init:self
  queue: deque[tuple[str, str]] = deque([(self_id, "self")])

  while queue:
    person_id, legacy_code = queue.popleft()

    father_id = graph.father_map.get(person_id)
    mother_id = graph.mother_map.get(person_id)

    if father_id and father_id not in path_map:
      father_code = legacy_code + "F" if legacy_code != "self" else "F"
      path_map[father_id] = father_code
      queue.append((father_id, father_code))

    if mother_id and mother_id not in path_map:
      mother_code = legacy_code + "M" if legacy_code != "self" else "M"
      path_map[mother_id] = mother_code
      queue.append((mother_id, mother_code))

  return path_map


def get_ancestors(graph: graph_models.Graph, person_id: str) -> set[str]:
  """Get all ancestor IDs for a person (including the person themselves)."""
  ancestors: set[str] = {person_id}
  queue: deque[str] = deque([person_id])

  while queue:
    pid = queue.popleft()

    father_id = graph.father_map.get(pid)
    if father_id and father_id not in ancestors:
      ancestors.add(father_id)
      queue.append(father_id)

    mother_id = graph.mother_map.get(pid)
    if mother_id and mother_id not in ancestors:
      ancestors.add(mother_id)
      queue.append(mother_id)

  return ancestors


def load_legacy_sources(legacy_dir: Path) -> dict[str, list[LegacyRecord]]:
  """Load legacy records grouped by legacy code.

  Returns:
    Dict mapping legacy_code -> list of LegacyRecords
  """
  records: dict[str, list[LegacyRecord]] = {}

  for file_path in legacy_dir.glob("*.json"):
    filename = file_path.stem  # e.g., "FF_birth_0" or "FFFFF_FFFFM_marriage_0"

    # Parse filename to extract subjects and event type
    parts = filename.rsplit("_", 2)  # Split from right: [subjects, event_type, number]
    if len(parts) < 3:
      continue

    event_type = parts[-2]  # birth, death, marriage, personal
    number = parts[-1]  # 0, 1, etc.

    # The subjects part (everything before event_type_number)
    subjects_part = filename[: -(len(event_type) + len(number) + 2)]

    # For marriage, subjects are separated by underscore
    subjects = subjects_part.split("_") if event_type == "marriage" and "_" in subjects_part else [subjects_part]

    # Read the file to get URL
    try:
      data = json.loads(file_path.read_text())
      urls = data.get("urls")
      url = urls.get("openarchieven") if urls else None
    except (json.JSONDecodeError, OSError):
      url = None

    # Create record for each subject
    for subject in subjects:
      record = LegacyRecord(
        legacy_code=subject,
        event_type=event_type,
        url=url,
        subjects=subjects,
      )
      if subject not in records:
        records[subject] = []
      records[subject].append(record)

  return records


def person_has_direct_role(source: graph_models.Source, person_id: str) -> bool:
  """Check if person has a primary role for this source's event type."""
  primary_roles = PRIMARY_ROLES_BY_EVENT.get(source.event_type, set())
  return any(pid == person_id and role in primary_roles for role, pid in source.role_map.items())


def get_direct_sources(graph: graph_models.Graph, person_id: str) -> list[graph_models.Source]:
  """Get sources where person has a direct role."""
  sources = graph.source_map.get(person_id, ())
  return [s for s in sources if person_has_direct_role(s, person_id)]


def event_type_to_code(event_type: graph_models.EventType) -> str:
  """Convert event type to single-letter code."""
  return {
    graph_models.EventType.BIRTH: "b",
    graph_models.EventType.DEATH: "d",
    graph_models.EventType.MARRIAGE: "m",
    graph_models.EventType.PERSONAL: "p",
    graph_models.EventType.OTHER: "o",
  }.get(event_type, "?")


def legacy_type_to_code(event_type: str) -> str:
  """Convert legacy event type string to single-letter code."""
  return {
    "birth": "b",
    "death": "d",
    "marriage": "m",
    "personal": "p",
  }.get(event_type, "?")


def get_person_display_name(graph: graph_models.Graph, person_id: str) -> str:
  """Get a displayable name for a person."""
  names = querying.person_names(graph, person_id)
  if names:
    return str(names[0])
  return "(unknown)"


def compare(
  source_dirs: list[Path],
  person_id: str,
  legacy_dir: Path,
) -> None:
  """Compare our graph against legacy output and print differences."""
  # Load our sources from all source dirs
  all_sources: list[graph_models.Source] = []
  for source_dir in source_dirs:
    all_sources.extend(source_storage.load(source_dir))

  # Build graph
  graph = querying.create_graph(all_sources)

  # Build path map from init:self
  path_map = build_path_map(graph)

  # Get the legacy code for the provided person_id
  if person_id not in path_map:
    print(f"Error: {person_id} not found in path map (not an ancestor of init:self)")
    return

  starting_legacy_code = path_map[person_id]

  # Get all ancestors of the provided person
  ancestors = get_ancestors(graph, person_id)

  # Filter path_map to only include provided person and their ancestors
  filtered_path_map = {pid: code for pid, code in path_map.items() if pid in ancestors}

  # Load legacy sources
  legacy_sources = load_legacy_sources(legacy_dir)

  print(f"=== Comparing {person_id} ({starting_legacy_code}) against legacy ===\n")

  # Sort by legacy code length (shorter = closer to self)
  sorted_persons = sorted(filtered_path_map.items(), key=lambda x: (len(x[1]), x[1]))

  for our_id, legacy_code in sorted_persons:
    our_sources = get_direct_sources(graph, our_id)
    legacy_records = legacy_sources.get(legacy_code, [])

    # Check if this person exists in legacy
    if not legacy_records:
      print(f"Skipping {our_id} ({legacy_code}) - not in legacy")
      continue

    # Skip if we have no direct sources for this person
    if not our_sources:
      continue

    # Get person name
    name = get_person_display_name(graph, our_id)
    print(f"{our_id} | {legacy_code} | {name}")

    # Build URL -> event_type mappings for our sources
    our_urls: dict[str, str] = {}  # url -> event_type code
    for source in our_sources:
      url = source.urls.get("openarchieven")
      if url:
        our_urls[url] = event_type_to_code(source.event_type)

    # Build URL -> event_type mappings for legacy sources
    legacy_urls: dict[str, str] = {}  # url -> event_type code
    for record in legacy_records:
      if record.url:
        legacy_urls[record.url] = legacy_type_to_code(record.event_type)

    # Find all unique URLs
    all_urls = set(our_urls.keys()) | set(legacy_urls.keys())

    # Compare and print
    for url in sorted(all_urls):
      our_type = our_urls.get(url, "?")
      legacy_type = legacy_urls.get(url, "?")

      if url in our_urls and url in legacy_urls:
        indicator = "[=]"
      elif url in legacy_urls:
        indicator = "[-]"
      else:
        indicator = "[+]"

      print(f"{indicator} {our_type}{legacy_type} {url}")

    print()  # Empty line between persons
