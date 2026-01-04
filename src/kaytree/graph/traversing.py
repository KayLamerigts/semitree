from collections import deque
from collections.abc import Callable

from kaytree.graph import models as graph_models


def ancestor_couple_bfs(
  graph: graph_models.Graph,
  reference_ids: list[str],
  process_fn: Callable[[str | None, str | None], None],
  max_couples: int | None = None,
  should_search_parents: Callable[[str], bool] | None = None,
) -> int:
  """Traverse ancestral couples in BFS order, calling process_fn for each couple.

  Reads parent maps AFTER processing each couple, so newly discovered
  ancestors are added to the queue.

  Args:
    reference_ids: List of person IDs to start from.
    max_couples: Maximum number of couples to process. None means no limit.
    should_search_parents: Optional callback to check if a person's parents should
      be searched. If None, all parents are searched. If provided, only adds person
      to queue if callback returns True.

  Returns:
    Number of couples processed.
  """
  queue: deque[str] = deque(reference_ids)
  visited: set[str] = set()
  couples_processed = 0

  while queue:
    if max_couples is not None and couples_processed >= max_couples:
      break

    child_id = queue.popleft()
    if child_id in visited:
      continue
    visited.add(child_id)

    father_id = graph.father_map.get(child_id)
    mother_id = graph.mother_map.get(child_id)

    if father_id is not None or mother_id is not None:
      process_fn(father_id, mother_id)
      couples_processed += 1

    # Re-read after processing in case new parents were discovered
    father_id = graph.father_map.get(child_id)
    mother_id = graph.mother_map.get(child_id)

    # Only add to queue if the person should have their parents searched
    # (i.e., they have birth or marriage records, not just death)
    if father_id and father_id not in visited:
      if should_search_parents is None or should_search_parents(father_id):
        queue.append(father_id)
    if mother_id and mother_id not in visited:
      if should_search_parents is None or should_search_parents(mother_id):
        queue.append(mother_id)

  return couples_processed
