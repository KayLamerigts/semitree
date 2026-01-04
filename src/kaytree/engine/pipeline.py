from functools import partial
from pathlib import Path

from kaytree.engine import searching
from kaytree.engine.fuzzy_name_matching import samish_name
from kaytree.graph import models as graph_models
from kaytree.graph import querying as graph_querying
from kaytree.graph import source_storage
from kaytree.graph import traversing as graph_traversing


def _generate_person_id(graph: graph_models.Graph) -> str:
  """Generate a new sequential person ID."""
  person_id = f"person:{graph.next_person_id}"
  object.__setattr__(graph, "next_person_id", graph.next_person_id + 1)
  return person_id


def _display_name(graph: graph_models.Graph, person_id: str | None) -> str:
  """Get a display name for a person, or '?' if unknown."""
  if not person_id:
    return "?"
  names = graph_querying.person_names(graph, person_id)
  if names:
    return str(names[0])
  return person_id


def run(
  source_dirs: list[Path],
  reference_ids: list[str],
  output_dir: Path | None = None,
  max_couples: int | None = None,
  debug_ids: list[str] | None = None,
) -> tuple[graph_models.Graph, int, list[tuple[str, str]]]:
  """BFS traversal from reference persons through ancestors.

  Args:
    reference_ids: List of person IDs to start from.
    debug_ids: Person IDs to debug trace. None means all, empty list means none.

  Returns:
    Tuple of (graph, couples_processed, unknown_types).
  """
  searching.unknown_types.clear()
  print(f"[run] Starting from reference_ids={reference_ids}")
  sources: list[graph_models.Source] = []
  for source_dir in source_dirs:
    if source_dir.exists():
      sources.extend(source_storage.load(source_dir))
  print(f"[run] Loaded {len(sources)} sources from {source_dirs}")
  graph = graph_querying.create_graph(sources)

  process_fn = partial(process_couple, output_dir, graph, debug_ids)
  should_search_parents_fn = partial(_has_birth_or_marriage, graph)
  couples_processed = graph_traversing.ancestor_couple_bfs(
    graph, reference_ids, process_fn, max_couples, should_search_parents_fn
  )

  print(f"[run] Done. Graph has {len(graph.sources)} sources")
  return graph, couples_processed, searching.unknown_types


def process_couple(
  output_dir: Path | None,
  graph: graph_models.Graph,
  debug_ids: list[str] | None,
  father_id: str | None,
  mother_id: str | None,
) -> None:
  """Process both parents. Retries spouse when new context is found."""

  def label(pid: str | None) -> str:
    if not pid:
      return "?"
    return f"{_display_name(graph, pid)} ({pid})"

  print(f"\n[couple] [{label(father_id)}] + [{label(mother_id)}]")

  should_search_father = True
  should_search_mother = True

  while should_search_father or should_search_mother:
    if should_search_father and father_id is not None:
      found = process_person(output_dir, graph, debug_ids, father_id, graph_models.Sex.MALE, father_id, mother_id)
      should_search_father = False  # Just searched, set to False
      if found:
        should_search_mother = True  # Found something, retry spouse
    else:
      should_search_father = False

    if should_search_mother and mother_id is not None:
      found = process_person(output_dir, graph, debug_ids, mother_id, graph_models.Sex.FEMALE, father_id, mother_id)
      should_search_mother = False  # Just searched, set to False
      if found:
        should_search_father = True  # Found something, retry spouse
    else:
      should_search_mother = False


def _has_birth_or_marriage(graph: graph_models.Graph, person_id: str) -> bool:
  """Check if person has a birth or marriage record from API.

  Only persons with birth or marriage records should have their parents searched.
  Death-only records provide loose year constraints that cause constraint degradation.

  Exception: init: persons always return True since they are seed data.
  """
  # init: persons are seed data - always allow searching their parents
  if person_id.startswith("init:"):
    return True

  for source in graph.source_map.get(person_id, ()):
    if source.origin != graph_models.SourceOrigin.API:
      continue
    if source.event_type == graph_models.EventType.BIRTH:
      # Check if person is the child in the birth record
      person_roles = {role for role, pid in source.role_map.items() if pid == person_id}
      if graph_models.Role.CHILD in person_roles:
        return True
    elif source.event_type == graph_models.EventType.MARRIAGE:
      # Check if person is husband or wife in the marriage record
      person_roles = {role for role, pid in source.role_map.items() if pid == person_id}
      if graph_models.Role.HUSBAND in person_roles or graph_models.Role.WIFE in person_roles:
        return True
  return False


def _missing_event_types(
  graph: graph_models.Graph, person_id: str, sex: graph_models.Sex
) -> list[graph_models.EventType]:
  """Return event types where the person doesn't have an API source in the target role."""
  # Target roles for each event type
  target_roles: dict[graph_models.EventType, set[graph_models.Role]] = {
    graph_models.EventType.BIRTH: {graph_models.Role.CHILD},
    graph_models.EventType.DEATH: {graph_models.Role.DECEASED},
    graph_models.EventType.MARRIAGE: {graph_models.Role.HUSBAND, graph_models.Role.WIFE},
  }

  found_types: set[graph_models.EventType] = set()
  for source in graph.source_map.get(person_id, ()):
    if source.origin != graph_models.SourceOrigin.API:
      continue
    # Check if person is in a target role for this event type
    person_roles = {role for role, pid in source.role_map.items() if pid == person_id}
    expected_roles = target_roles.get(source.event_type, set())
    if person_roles & expected_roles:
      found_types.add(source.event_type)

  return [
    et
    for et in [graph_models.EventType.MARRIAGE, graph_models.EventType.BIRTH, graph_models.EventType.DEATH]
    if et not in found_types
  ]


def process_person(
  output_dir: Path | None,
  graph: graph_models.Graph,
  debug_ids: list[str] | None,
  person_id: str,
  sex: graph_models.Sex,
  couple_father_id: str | None = None,
  couple_mother_id: str | None = None,
) -> bool:
  """Process events for a person. Only retries events when new context is found."""
  # Skip init:X IDs - these are placeholders from initial data
  if person_id.startswith("init:"):
    return False

  missing = _missing_event_types(graph, person_id, sex)
  if not missing:
    return False

  should_search = {et: True for et in missing}
  found_events: set[graph_models.EventType] = set()
  found_ever = False
  printed_header = False

  while any(should_search.values()):
    for event_type in missing:
      if not should_search[event_type]:
        continue

      if not printed_header:
        print(f"  [{_display_name(graph, person_id)} ({person_id})]")
        printed_header = True

      found = process_event(
        output_dir, graph, debug_ids, person_id, event_type, sex, couple_father_id, couple_mother_id
      )
      should_search[event_type] = False

      if found:
        found_ever = True
        found_events.add(event_type)
        # Reset others that haven't been found yet
        for other in missing:
          if other not in found_events:
            should_search[other] = True

  return found_ever


def process_event(
  output_dir: Path | None,
  graph: graph_models.Graph,
  debug_ids: list[str] | None,
  person_id: str,
  event_type: graph_models.EventType,
  sex: graph_models.Sex,
  couple_father_id: str | None = None,
  couple_mother_id: str | None = None,
) -> bool:
  """Orchestrate search for a single event. Returns True if source found."""
  display_name = _display_name(graph, person_id)
  sources = search_event(
    output_dir, graph, debug_ids, person_id, event_type, sex, display_name, couple_father_id, couple_mother_id
  )
  if sources:
    role = role_for_event(event_type, sex)
    saved_ids: list[str] = []
    for src in sources:
      remapped = remap_source_id(src, person_id, graph)
      remapped = remap_role_ids(remapped, person_id, role, graph)
      save_source(output_dir, graph, remapped)
      saved_ids.append(remapped.source_id)
    print(f"        → {', '.join(saved_ids)}")
    return True
  return False


def role_for_event(event_type: graph_models.EventType, sex: graph_models.Sex) -> graph_models.Role:
  """Get the target role for an event type and sex."""
  if event_type == graph_models.EventType.BIRTH:
    return graph_models.Role.CHILD
  elif event_type == graph_models.EventType.DEATH:
    return graph_models.Role.DECEASED
  elif event_type == graph_models.EventType.MARRIAGE:
    return graph_models.Role.HUSBAND if sex == graph_models.Sex.MALE else graph_models.Role.WIFE
  raise ValueError(f"Unknown event type: {event_type}")


def search_event(
  output_dir: Path | None,
  graph: graph_models.Graph,
  debug_ids: list[str] | None,
  person_id: str,
  event_type: graph_models.EventType,
  sex: graph_models.Sex,
  display_name: str,
  couple_father_id: str | None = None,
  couple_mother_id: str | None = None,
) -> list[graph_models.Source]:
  """Search OA API for an event. Returns valid sources if found."""
  role = role_for_event(event_type, sex)
  return searching.search_event(
    output_dir, graph, debug_ids, person_id, event_type, role, sex, display_name, couple_father_id, couple_mother_id
  )


def save_source(output_dir: Path | None, graph: graph_models.Graph, source: graph_models.Source) -> None:
  """Save a source record and update the graph."""
  graph_querying.add_source(graph, source)
  if output_dir:
    source_storage.write_source(output_dir, source)


def remap_source_id(
  source: graph_models.Source,
  person_id: str,
  graph: graph_models.Graph,
) -> graph_models.Source:
  """Generate new source_id in format api:{person_id}:{event_type}:{number}."""
  event_type_str = source.event_type.value
  existing_count = _count_sources_for_person_event(graph, person_id, source.event_type)
  new_source_id = f"api:{person_id}:{event_type_str}:{existing_count}"

  return graph_models.Source(
    source_id=new_source_id,
    event_type=source.event_type,
    urls=source.urls,
    metadata=source.metadata,
    role_map=source.role_map,
    role_facts=source.role_facts,
    witnesses=source.witnesses,
    event=source.event,
    origin=source.origin,
    previous_spouse=source.previous_spouse,
  )


def _count_sources_for_person_event(
  graph: graph_models.Graph,
  person_id: str,
  event_type: graph_models.EventType,
) -> int:
  """Count existing sources for a person and event type."""
  sources = graph.source_map.get(person_id, ())
  return sum(1 for s in sources if s.event_type == event_type)


def remap_role_ids(
  source: graph_models.Source,
  person_id: str,
  role: graph_models.Role,
  graph: graph_models.Graph,
) -> graph_models.Source:
  """Rewrite source.role_map to use graph IDs instead of local IDs."""
  old_map = source.role_map
  new_map: dict[graph_models.Role, str] = {}

  # Get spouse_id if we know it (needed for spouse's parents)
  spouse_id = graph.spouse_map.get(person_id)

  for source_role, _local_id in old_map.items():
    graph_id = _resolve_role_id(source_role, role, person_id, spouse_id, graph, source)
    if graph_id == "":
      continue  # Skip this role entirely
    new_map[source_role] = graph_id if graph_id else _generate_person_id(graph)

  return graph_models.Source(
    source_id=source.source_id,
    event_type=source.event_type,
    urls=source.urls,
    metadata=source.metadata,
    role_map=new_map,
    role_facts=source.role_facts,
    witnesses=source.witnesses,
    event=source.event,
    origin=source.origin,
    previous_spouse=source.previous_spouse,
  )


def _resolve_role_id(
  source_role: graph_models.Role,
  target_role: graph_models.Role,
  person_id: str,
  spouse_id: str | None,
  graph: graph_models.Graph,
  source: graph_models.Source,
) -> str | None:
  """Resolve a source role to a graph ID, None to generate new ID, or "" to skip."""
  # Target role maps to the person we searched for
  if source_role == target_role:
    return person_id

  # Parents of the target person
  if source_role == graph_models.Role.FATHER:
    return graph.father_map.get(person_id)
  if source_role == graph_models.Role.MOTHER:
    return graph.mother_map.get(person_id)

  # Spouse (for death/marriage) - check names match before reusing spouse_id
  if source_role in (graph_models.Role.HUSBAND, graph_models.Role.WIFE) and source_role != target_role:
    if not spouse_id:
      return None

    # Get source spouse name from role_facts
    source_spouse_name = None
    for fact in source.role_facts:
      if isinstance(fact, graph_models.NameFact) and fact.role == source_role:
        source_spouse_name = fact.value
        break

    known_spouse_names = graph_querying.person_names(graph, spouse_id)

    # Check if source spouse matches known spouse
    if source_spouse_name and known_spouse_names:
      for known_name in known_spouse_names:
        if samish_name(source_spouse_name, known_name):
          return spouse_id

      # Names don't match - check if previous_spouse matches known spouse
      # (from "weduwe van Petrus Smulders" - the person we actually care about)
      # In this case, skip the spouse role entirely - we don't care about the other guy
      if source.previous_spouse:
        for known_name in known_spouse_names:
          if samish_name(source.previous_spouse, known_name):
            return ""  # Skip this role - previous spouse is the one we care about

      # Neither matches - return None to generate new person
      return None

    return spouse_id

  # Target person's parents in marriage records (HUSBAND_FATHER, etc.)
  if target_role == graph_models.Role.HUSBAND:
    if source_role == graph_models.Role.HUSBAND_FATHER:
      return graph.father_map.get(person_id)
    if source_role == graph_models.Role.HUSBAND_MOTHER:
      return graph.mother_map.get(person_id)
    if source_role == graph_models.Role.WIFE_FATHER:
      return graph.father_map.get(spouse_id) if spouse_id else None
    if source_role == graph_models.Role.WIFE_MOTHER:
      return graph.mother_map.get(spouse_id) if spouse_id else None

  if target_role == graph_models.Role.WIFE:
    if source_role == graph_models.Role.WIFE_FATHER:
      return graph.father_map.get(person_id)
    if source_role == graph_models.Role.WIFE_MOTHER:
      return graph.mother_map.get(person_id)
    if source_role == graph_models.Role.HUSBAND_FATHER:
      return graph.father_map.get(spouse_id) if spouse_id else None
    if source_role == graph_models.Role.HUSBAND_MOTHER:
      return graph.mother_map.get(spouse_id) if spouse_id else None

  return None
