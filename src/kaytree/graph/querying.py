from frozendict import frozendict

from kaytree.graph import models as graph_models

PARENT_ROLES: dict[graph_models.Role, tuple[graph_models.Role, graph_models.Role]] = {
  graph_models.Role.CHILD: (graph_models.Role.FATHER, graph_models.Role.MOTHER),
  graph_models.Role.DECEASED: (graph_models.Role.FATHER, graph_models.Role.MOTHER),
  graph_models.Role.HUSBAND: (graph_models.Role.HUSBAND_FATHER, graph_models.Role.HUSBAND_MOTHER),
  graph_models.Role.WIFE: (graph_models.Role.WIFE_FATHER, graph_models.Role.WIFE_MOTHER),
}

# Roles that imply sex
MALE_ROLES = {
  graph_models.Role.HUSBAND,
  graph_models.Role.FATHER,
  graph_models.Role.HUSBAND_FATHER,
  graph_models.Role.WIFE_FATHER,
}
FEMALE_ROLES = {
  graph_models.Role.WIFE,
  graph_models.Role.MOTHER,
  graph_models.Role.HUSBAND_MOTHER,
  graph_models.Role.WIFE_MOTHER,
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

  # Find highest person:N ID to avoid collisions
  max_id = 0
  for source in sources:
    for person_id in source.role_map.values():
      if person_id.startswith("person:"):
        try:
          num = int(person_id.split(":")[1])
          max_id = max(max_id, num)
        except ValueError:
          pass
  object.__setattr__(graph, "next_person_id", max_id + 1)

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

  new_spouse_map = dict(graph.spouse_map)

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

    # Infer spouse when both parents are known
    final_father = new_father_map.get(child_id)
    final_mother = new_mother_map.get(child_id)
    if final_father and final_mother:
      new_spouse_map[final_father] = final_mother
      new_spouse_map[final_mother] = final_father

  # Also handle explicit husband/wife roles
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


def person_birth_dates(graph: graph_models.Graph, person_id: str) -> list[graph_models.Date]:
  """Return all known birth dates for a person."""
  dates: list[graph_models.Date] = []
  for fact in person_facts(graph, person_id):
    if isinstance(fact, graph_models.BirthFact) and fact.value.date:
      dates.append(fact.value.date)
  return dates


def person_death_years(graph: graph_models.Graph, person_id: str) -> list[int]:
  years: set[int] = set()
  for fact in person_facts(graph, person_id):
    if isinstance(fact, graph_models.DeathFact) and fact.value.date:
      years.add(fact.value.date.year)
  return sorted(years)


def person_death_dates(graph: graph_models.Graph, person_id: str) -> list[graph_models.Date]:
  """Return all known death dates for a person."""
  dates: list[graph_models.Date] = []
  for fact in person_facts(graph, person_id):
    if isinstance(fact, graph_models.DeathFact) and fact.value.date:
      dates.append(fact.value.date)
  return dates


def person_marriage_dates(graph: graph_models.Graph, person_id: str) -> list[graph_models.Date]:
  """Return all known marriage dates for a person."""
  dates: list[graph_models.Date] = []
  for fact in person_facts(graph, person_id):
    if isinstance(fact, graph_models.MarriageFact) and fact.value.date:
      dates.append(fact.value.date)
  return dates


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


def person_places(graph: graph_models.Graph, person_id: str) -> list[str]:
  """Return all known places (birth, marriage, death) for a person."""
  places: set[str] = set()
  for fact in person_facts(graph, person_id):
    if (
      isinstance(fact, (graph_models.BirthFact, graph_models.DeathFact, graph_models.MarriageFact)) and fact.value.place
    ):
      places.add(fact.value.place)
  return sorted(places)


def validate_source(graph: graph_models.Graph, source: graph_models.Source) -> None:
  """Validate that a source doesn't conflict with existing relationships in the graph.

  Raises ValueError if the source would set a different father, mother, or spouse
  for a person who already has one assigned.
  """
  role_map = source.role_map

  # Check parent-child relationship conflicts and inferred spouse conflicts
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

    # Check inferred spouse conflicts (parents of same child are spouses)
    final_father = new_father_id or graph.father_map.get(child_id)
    final_mother = new_mother_id or graph.mother_map.get(child_id)
    if final_father and final_mother:
      existing_spouse_of_father = graph.spouse_map.get(final_father)
      if existing_spouse_of_father and existing_spouse_of_father != final_mother:
        raise ValueError(
          f"Spouse conflict for {final_father}: existing {existing_spouse_of_father}, inferred {final_mother}"
        )
      existing_spouse_of_mother = graph.spouse_map.get(final_mother)
      if existing_spouse_of_mother and existing_spouse_of_mother != final_father:
        raise ValueError(
          f"Spouse conflict for {final_mother}: existing {existing_spouse_of_mother}, inferred {final_father}"
        )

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


def person_search_names(
  graph: graph_models.Graph,
  person_id: str,
  sex: graph_models.Sex,
  child_id: str | None = None,
) -> tuple[list[str], list[str], list[str]]:
  """Get names for searching a person's records.

  Returns:
    Tuple of (full_names, last_names, child_extra_last_names)
    - full_names: Full name strings for strict matching
    - last_names: Last names for fallback matching
    - child_extra_last_names: Child's last names not in target's names
      (only populated for MALE searches - fathers inherit to children)
  """
  names = person_names(graph, person_id)
  full_names = [str(name) for name in names]
  target_last_names = {name.last for name in names}
  last_names_set = set(target_last_names)

  child_extra_last_names: list[str] = []

  # Only include child's last name for father searches (MALE)
  # Children inherit their father's last name, not mother's
  if sex == graph_models.Sex.MALE and child_id:
    child_names = person_names(graph, child_id)
    for name in child_names:
      last_names_set.add(name.last)
      if name.last not in target_last_names:
        child_extra_last_names.append(name.last)

  return full_names, list(last_names_set), child_extra_last_names


def person_sex_establishing_names(
  graph: graph_models.Graph, person_id: str, expected_sex: graph_models.Sex
) -> list[graph_models.Name]:
  """Return names from sources that establish the expected sex for this person.

  Sex is established via:
  - Explicit SexFact matching expected_sex
  - Implied from role: HUSBAND/FATHER/HUSBAND_FATHER/WIFE_FATHER = male
                       WIFE/MOTHER/HUSBAND_MOTHER/WIFE_MOTHER = female

  Only returns names from sources where the established sex matches expected_sex.
  """
  names: list[graph_models.Name] = []
  target_roles = MALE_ROLES if expected_sex == graph_models.Sex.MALE else FEMALE_ROLES

  for source in graph.source_map.get(person_id, []):
    person_roles = {role for role, pid in source.role_map.items() if pid == person_id}

    # Check for explicit SexFact matching expected_sex
    has_explicit_sex = any(
      isinstance(fact, graph_models.SexFact) and fact.role in person_roles and fact.value == expected_sex
      for fact in source.role_facts
    )

    # Check for implied sex from role matching expected_sex
    has_implied_sex = bool(person_roles & target_roles)

    if has_explicit_sex or has_implied_sex:
      # Get names from this source for the person's roles
      for fact in source.role_facts:
        if isinstance(fact, graph_models.NameFact) and fact.role in person_roles:
          names.append(fact.value)

  return names
