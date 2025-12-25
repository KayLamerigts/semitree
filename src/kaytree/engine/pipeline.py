from pathlib import Path

from kaytree.graph import models as graph_models
from kaytree.graph import querying as graph_querying
from kaytree.graph import source_storage
from kaytree.graph import traversing as graph_traversing


def run(sources_path: Path, reference_id: str) -> graph_models.Graph:
  """BFS traversal from reference person through ancestors."""
  if sources_path.exists():
    sources = source_storage.load(sources_path)
    graph = graph_querying.create_graph(sources)
  else:
    graph = graph_querying.create_graph([])

  for father_id, mother_id in graph_traversing.couple_bfs(graph, reference_id):
    process_couple(sources_path, graph, father_id, mother_id)

  return graph


def process_couple(
  sources_path: Path,
  graph: graph_models.Graph,
  father_id: str | None,
  mother_id: str | None,
) -> None:
  """Process both parents, looping while new sources are found."""
  while True:
    found_any = False

    if father_id:
      found_any |= process_person(sources_path, graph, father_id)
    if mother_id:
      found_any |= process_person(sources_path, graph, mother_id)

    if not found_any:
      break


def process_person(sources_path: Path, graph: graph_models.Graph, person_id: str) -> bool:
  """Process events for a person, looping while new sources are found."""
  found_ever = False

  while True:
    found_any = False

    for event_type in [
      graph_models.EventType.DEATH,
      graph_models.EventType.MARRIAGE,
      graph_models.EventType.BIRTH,
    ]:
      found_any |= process_event(sources_path, graph, person_id, event_type)

    if not found_any:
      break
    found_ever = True

  return found_ever


def process_event(
  sources_path: Path,
  graph: graph_models.Graph,
  person_id: str,
  event_type: graph_models.EventType,
) -> bool:
  """Orchestrate search for a single event. Returns True if source found."""
  source = search_event(graph, person_id, event_type)
  if source:
    save_source(sources_path, graph, source)
    return True
  return False


def search_event(
  graph: graph_models.Graph,
  person_id: str,
  event_type: graph_models.EventType,
) -> graph_models.SourceRecord | None:
  """Search OA API for an event. Returns the source if found."""
  # TODO: Build search query from person context (name, year range)
  # TODO: Call oa.api.search()
  # TODO: Parse response into SourceRecord
  return None


def save_source(sources_path: Path, graph: graph_models.Graph, source: graph_models.SourceRecord) -> None:
  """Save a source record and update the graph."""
  graph_querying.add_source(graph, source)
  source_storage.write_source(sources_path, source)
