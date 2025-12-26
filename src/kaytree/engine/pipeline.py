from functools import partial
from pathlib import Path

from kaytree.engine import searching
from kaytree.engine.searching import RejectionCache
from kaytree.graph import models as graph_models
from kaytree.graph import querying as graph_querying
from kaytree.graph import source_storage
from kaytree.graph import traversing as graph_traversing


def run(source_dirs: list[Path], reference_id: str, output_dir: Path | None = None) -> graph_models.Graph:
  """BFS traversal from reference person through ancestors."""
  sources: list[graph_models.Source] = []
  for source_dir in source_dirs:
    if source_dir.exists():
      sources.extend(source_storage.load(source_dir))
  graph = graph_querying.create_graph(sources)
  cache: RejectionCache = {}

  process_fn = partial(process_couple, output_dir, graph, cache)
  graph_traversing.ancestor_couple_bfs(graph, reference_id, process_fn)

  return graph


def process_couple(
  output_dir: Path | None,
  graph: graph_models.Graph,
  cache: RejectionCache,
  father_id: str | None,
  mother_id: str | None,
) -> None:
  """Process both parents, looping while new sources are found."""
  while True:
    found_any = False

    if father_id:
      found_any |= process_person(output_dir, graph, cache, father_id, graph_models.Sex.MALE)
    if mother_id:
      found_any |= process_person(output_dir, graph, cache, mother_id, graph_models.Sex.FEMALE)

    if not found_any:
      break


def process_person(
  output_dir: Path | None,
  graph: graph_models.Graph,
  cache: RejectionCache,
  person_id: str,
  sex: graph_models.Sex,
) -> bool:
  """Process events for a person, looping while new sources are found."""
  found_ever = False

  while True:
    found_any = False

    for event_type in [
      graph_models.EventType.DEATH,
      graph_models.EventType.MARRIAGE,
      graph_models.EventType.BIRTH,
    ]:
      found_any |= process_event(output_dir, graph, cache, person_id, event_type, sex)

    if not found_any:
      break
    found_ever = True

  return found_ever


def process_event(
  output_dir: Path | None,
  graph: graph_models.Graph,
  cache: RejectionCache,
  person_id: str,
  event_type: graph_models.EventType,
  sex: graph_models.Sex,
) -> bool:
  """Orchestrate search for a single event. Returns True if source found."""
  source = search_event(graph, cache, person_id, event_type, sex)
  if source:
    save_source(output_dir, graph, source)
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
  graph: graph_models.Graph,
  cache: RejectionCache,
  person_id: str,
  event_type: graph_models.EventType,
  sex: graph_models.Sex,
) -> graph_models.Source | None:
  """Search OA API for an event. Returns the source if found."""
  role = role_for_event(event_type, sex)
  return searching.search_event_with_role(graph, cache, person_id, event_type, role)


def save_source(output_dir: Path | None, graph: graph_models.Graph, source: graph_models.Source) -> None:
  """Save a source record and update the graph."""
  graph_querying.add_source(graph, source)
  if output_dir:
    source_storage.write_source(output_dir, source)
