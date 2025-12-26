from frozendict import frozendict

from kaytree.graph import models as graph_models

PARENT_ROLES: dict[graph_models.Role, tuple[graph_models.Role, graph_models.Role]] = {
  graph_models.Role.CHILD: (graph_models.Role.FATHER, graph_models.Role.MOTHER),
  graph_models.Role.HUSBAND: (graph_models.Role.HUSBAND_FATHER, graph_models.Role.HUSBAND_MOTHER),
  graph_models.Role.WIFE: (graph_models.Role.WIFE_FATHER, graph_models.Role.WIFE_MOTHER),
}

EVENT_FACT_ROLES: dict[
  tuple[graph_models.EventType, graph_models.Role],
  type[graph_models.RoleFact],
] = {
  (graph_models.EventType.BIRTH, graph_models.Role.CHILD): graph_models.BirthFact,
  (graph_models.EventType.DEATH, graph_models.Role.DECEASED): graph_models.DeathFact,
  (graph_models.EventType.MARRIAGE, graph_models.Role.HUSBAND): graph_models.MarriageFact,
  (graph_models.EventType.MARRIAGE, graph_models.Role.WIFE): graph_models.MarriageFact,
}


def create_graph(sources: list[graph_models.Source]) -> graph_models.Graph:
  graph = graph_models.Graph(
    sources=(),
    source_map=frozendict(),
    father_map=frozendict(),
    mother_map=frozendict(),
    child_map=frozendict(),
    spouse_map=frozendict(),
  )
  for source in sources:
    add_source(graph, source)
  return graph


def add_source(graph: graph_models.Graph, source: graph_models.Source) -> None:
  validate_source(graph, source)

  role_map = source.role_map

  # Build new source_map
  new_source_map = dict(graph.source_map)
  for _, person_id in role_map.items():
    existing = new_source_map.get(person_id, ())
    new_source_map[person_id] = (*existing, source)

  # Build new relationship maps
  new_father_map = dict(graph.father_map)
  new_mother_map = dict(graph.mother_map)
  new_child_map = dict(graph.child_map)

  for child_role, (father_role, mother_role) in PARENT_ROLES.items():
    child_id = role_map.get(child_role)
    if child_id is None:
      continue

    father_id = role_map.get(father_role)
    mother_id = role_map.get(mother_role)

    if father_id:
      new_father_map[child_id] = father_id
      new_child_map[father_id] = child_id

    if mother_id:
      new_mother_map[child_id] = mother_id
      new_child_map[mother_id] = child_id

  new_spouse_map = dict(graph.spouse_map)
  groom_id = role_map.get(graph_models.Role.HUSBAND)
  bride_id = role_map.get(graph_models.Role.WIFE)
  if groom_id and bride_id:
    new_spouse_map[groom_id] = bride_id
    new_spouse_map[bride_id] = groom_id

  # Replace frozen structures using object.__setattr__
  object.__setattr__(graph, "sources", (*graph.sources, source))
  object.__setattr__(graph, "source_map", frozendict(new_source_map))
  object.__setattr__(graph, "father_map", frozendict(new_father_map))
  object.__setattr__(graph, "mother_map", frozendict(new_mother_map))
  object.__setattr__(graph, "child_map", frozendict(new_child_map))
  object.__setattr__(graph, "spouse_map", frozendict(new_spouse_map))


def person_facts(graph: graph_models.Graph, person_id: str) -> list[graph_models.RoleFact]:
  facts = []
  for source in graph.source_map.get(person_id, []):
    person_roles = {role for role, pid in source.role_map.items() if pid == person_id}

    for fact in source.role_facts:
      if fact.role in person_roles:
        facts.append(fact)

    for role in person_roles:
      fact_class = EVENT_FACT_ROLES.get((source.event_type, role))
      if fact_class and source.event:
        facts.append(fact_class(role=role, value=source.event))

  return facts


def person_names(graph: graph_models.Graph, person_id: str) -> list[graph_models.Name]:
  names: set[graph_models.Name] = set()
  for fact in person_facts(graph, person_id):
    if isinstance(fact, graph_models.NameFact):
      names.add(fact.value)
  return sorted(list(names), key=str)


def person_birth_years(graph: graph_models.Graph, person_id: str) -> list[int]:
  years: set[int] = set()
  for fact in person_facts(graph, person_id):
    if isinstance(fact, graph_models.BirthFact) and fact.value.date:
      years.add(fact.value.date.year)
  return sorted(years)


def person_death_years(graph: graph_models.Graph, person_id: str) -> list[int]:
  years: set[int] = set()
  for fact in person_facts(graph, person_id):
    if isinstance(fact, graph_models.DeathFact) and fact.value.date:
      years.add(fact.value.date.year)
  return sorted(years)


def person_datestamped_ages(graph: graph_models.Graph, person_id: str) -> list[tuple[int, graph_models.Date]]:
  """Return list of (age, event_date) tuples from age facts."""
  ages: list[tuple[int, graph_models.Date]] = []
  for source in graph.source_map.get(person_id, []):
    person_roles = {role for role, pid in source.role_map.items() if pid == person_id}
    event_date = source.event.date if source.event else None
    if not event_date:
      continue
    for fact in source.role_facts:
      if isinstance(fact, graph_models.AgeYearsFact) and fact.role in person_roles:
        ages.append((fact.value, event_date))
  return ages


def validate_source(graph: graph_models.Graph, source: graph_models.Source) -> None:
  """Validate that a source doesn't conflict with existing relationships in the graph.

  Raises ValueError if the source would set a different father, mother, or spouse
  for a person who already has one assigned.
  """
  role_map = source.role_map

  # Check parent-child relationship conflicts
  for child_role, (father_role, mother_role) in PARENT_ROLES.items():
    child_id = role_map.get(child_role)
    if child_id is None:
      continue

    # Check father conflict
    new_father_id = role_map.get(father_role)
    if new_father_id:
      existing_father_id = graph.father_map.get(child_id)
      if existing_father_id and existing_father_id != new_father_id:
        raise ValueError(f"Father conflict for {child_id}: existing {existing_father_id}, new {new_father_id}")

    # Check mother conflict
    new_mother_id = role_map.get(mother_role)
    if new_mother_id:
      existing_mother_id = graph.mother_map.get(child_id)
      if existing_mother_id and existing_mother_id != new_mother_id:
        raise ValueError(f"Mother conflict for {child_id}: existing {existing_mother_id}, new {new_mother_id}")

  # Check spouse conflicts
  groom_id = role_map.get(graph_models.Role.HUSBAND)
  bride_id = role_map.get(graph_models.Role.WIFE)
  if groom_id and bride_id:
    existing_spouse_of_groom = graph.spouse_map.get(groom_id)
    if existing_spouse_of_groom and existing_spouse_of_groom != bride_id:
      raise ValueError(f"Spouse conflict for {groom_id}: existing {existing_spouse_of_groom}, new {bride_id}")

    existing_spouse_of_bride = graph.spouse_map.get(bride_id)
    if existing_spouse_of_bride and existing_spouse_of_bride != groom_id:
      raise ValueError(f"Spouse conflict for {bride_id}: existing {existing_spouse_of_bride}, new {groom_id}")
