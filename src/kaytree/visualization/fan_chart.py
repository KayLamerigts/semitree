"""Shared utilities for fan chart visualizations."""

from dataclasses import dataclass, field

from kaytree.graph import querying
from kaytree.graph.models import BirthFact, DeathFact, Graph, MarriageFact


@dataclass
class AncestorInfo:
  """Information about an ancestor for fan chart display."""

  person_id: str | None  # None for unknown ancestors
  generation: int  # 0 = reference, 1 = parents, etc.
  position: int  # Ahnentafel number (1=ref, 2=father, 3=mother, ...)
  is_paternal: bool | None  # True if on father's side, None for reference person
  name: str | None
  birth_year: int | None
  birth_place: str | None
  death_year: int | None
  death_place: str | None
  marriage_year: int | None
  marriage_place: str | None
  source_urls: list[str] = field(default_factory=list)


def _get_generation(position: int) -> int:
  """Get generation number from ahnentafel position (0 = reference)."""
  if position < 1:
    raise ValueError(f"Invalid position: {position}")
  gen = 0
  while position >= 2:
    position //= 2
    gen += 1
  return gen


def _is_paternal(position: int) -> bool | None:
  """Check if position is on paternal side. None for reference (position 1)."""
  if position == 1:
    return None
  # Walk up to find if we're descended from position 2 (father) or 3 (mother)
  while position > 3:
    position //= 2
  return position == 2


def _get_person_info(graph: Graph, person_id: str) -> dict:
  """Extract all relevant info for a person from the graph."""
  names = querying.person_names(graph, person_id)
  name = str(names[0]) if names else None

  # Get birth info
  birth_year = None
  birth_place = None
  for fact in querying.person_facts(graph, person_id):
    if isinstance(fact, BirthFact):
      if fact.value.date and birth_year is None:
        birth_year = fact.value.date.year
      if fact.value.place and birth_place is None:
        birth_place = fact.value.place

  # Get death info
  death_year = None
  death_place = None
  for fact in querying.person_facts(graph, person_id):
    if isinstance(fact, DeathFact):
      if fact.value.date and death_year is None:
        death_year = fact.value.date.year
      if fact.value.place and death_place is None:
        death_place = fact.value.place

  # Get marriage info
  marriage_year = None
  marriage_place = None
  for fact in querying.person_facts(graph, person_id):
    if isinstance(fact, MarriageFact):
      if fact.value.date and marriage_year is None:
        marriage_year = fact.value.date.year
      if fact.value.place and marriage_place is None:
        marriage_place = fact.value.place

  # Collect source URLs
  source_urls = []
  for source in graph.source_map.get(person_id, []):
    for url in source.urls.values():
      if url not in source_urls:
        source_urls.append(url)

  return {
    "name": name,
    "birth_year": birth_year,
    "birth_place": birth_place,
    "death_year": death_year,
    "death_place": death_place,
    "marriage_year": marriage_year,
    "marriage_place": marriage_place,
    "source_urls": source_urls,
  }


def collect_ancestors(graph: Graph, reference_id: str, max_generations: int | None = None) -> list[AncestorInfo]:
  """Collect ancestor information in ahnentafel order.

  The ahnentafel numbering system:
  - 1 = reference person
  - 2 = father, 3 = mother
  - 4 = paternal grandfather, 5 = paternal grandmother
  - 6 = maternal grandfather, 7 = maternal grandmother
  - For any person N: father = 2*N, mother = 2*N+1

  Args:
    graph: The family tree graph
    reference_id: Person ID to start from
    max_generations: Maximum generations to include (None = all available)

  Returns:
    List of AncestorInfo objects in ahnentafel order (position 1, 2, 3, ...)
  """
  ancestors: list[AncestorInfo] = []

  # Queue of (position, person_id) tuples to process
  # person_id can be None for unknown ancestors
  queue: list[tuple[int, str | None]] = [(1, reference_id)]

  while queue:
    position, person_id = queue.pop(0)
    generation = _get_generation(position)

    # Check if we've exceeded max generations
    if max_generations is not None and generation > max_generations:
      continue

    # Get person info if they exist
    if person_id is not None:
      info = _get_person_info(graph, person_id)
      ancestor = AncestorInfo(
        person_id=person_id,
        generation=generation,
        position=position,
        is_paternal=_is_paternal(position),
        **info,
      )

      # Queue parents for processing
      father_id = graph.father_map.get(person_id)
      mother_id = graph.mother_map.get(person_id)

      # Only add parents if they exist or we have space for them
      if father_id is not None or mother_id is not None:
        queue.append((2 * position, father_id))
        queue.append((2 * position + 1, mother_id))
    else:
      # Unknown ancestor placeholder
      ancestor = AncestorInfo(
        person_id=None,
        generation=generation,
        position=position,
        is_paternal=_is_paternal(position),
        name=None,
        birth_year=None,
        birth_place=None,
        death_year=None,
        death_place=None,
        marriage_year=None,
        marriage_place=None,
        source_urls=[],
      )

    ancestors.append(ancestor)

  # Sort by position for consistent ordering
  ancestors.sort(key=lambda a: a.position)

  return ancestors


def get_max_generation(ancestors: list[AncestorInfo]) -> int:
  """Get the maximum generation number from a list of ancestors."""
  if not ancestors:
    return 0
  return max(a.generation for a in ancestors)
