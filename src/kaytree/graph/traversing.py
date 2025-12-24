from collections import deque
from collections.abc import Iterator

from kaytree.graph import models as graph_models
from kaytree.graph import querying as graph_querying


def couple_bfs(graph: graph_models.Graph, reference_id: str) -> Iterator[tuple[str | None, str | None]]:
  """Traverse ancestral couples in BFS order starting from a reference person."""
  children: deque[str] = deque([reference_id])

  while children:
    child_id = children.popleft()
    parents = graph_querying.person_parents(graph, child_id)

    father_id, mother_id = parents
    if father_id is None and mother_id is None:
      continue

    yield parents
    if father_id is not None:
      children.append(father_id)
    if mother_id is not None:
      children.append(mother_id)
