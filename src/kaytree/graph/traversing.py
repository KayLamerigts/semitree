from collections import deque
from collections.abc import Callable

from kaytree.graph import models as graph_models


def ancestor_couple_bfs(
  graph: graph_models.Graph,
  reference_id: str,
  process_fn: Callable[[str | None, str | None], None],
) -> None:
  """Traverse ancestral couples in BFS order, calling process_fn for each couple.

  Reads parent maps AFTER processing each couple, so newly discovered
  ancestors are added to the queue.
  """
  queue: deque[str] = deque([reference_id])
  visited: set[str] = set()

  while queue:
    child_id = queue.popleft()
    if child_id in visited:
      continue
    visited.add(child_id)

    father_id = graph.father_map.get(child_id)
    mother_id = graph.mother_map.get(child_id)

    if father_id is not None or mother_id is not None:
      process_fn(father_id, mother_id)

    # Re-read after processing in case new parents were discovered
    father_id = graph.father_map.get(child_id)
    mother_id = graph.mother_map.get(child_id)

    if father_id and father_id not in visited:
      queue.append(father_id)
    if mother_id and mother_id not in visited:
      queue.append(mother_id)
