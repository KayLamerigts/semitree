from collections import deque
from collections.abc import Iterator

from kaytree.graph import models as graph_models


def couple_bfs(graph: graph_models.Graph, reference_id: str) -> Iterator[tuple[str | None, str | None]]:
  """Traverse ancestral couples in BFS order starting from a reference person."""
  children: deque[str] = deque([reference_id])

  while children:
    child_id = children.popleft()
    father_id = graph.father_map.get(child_id)
    mother_id = graph.mother_map.get(child_id)

    if father_id is None and mother_id is None:
      continue

    yield (father_id, mother_id)
    if father_id is not None:
      children.append(father_id)
    if mother_id is not None:
      children.append(mother_id)
