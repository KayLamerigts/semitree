from frozendict import frozendict

from semitree.core import models
from semitree.core.name_matching import samish_name

PARENT_ROLES: dict[models.Role, tuple[models.Role, models.Role]] = {
  models.Role.CHILD: (models.Role.FATHER, models.Role.MOTHER),
  models.Role.DECEASED: (models.Role.FATHER, models.Role.MOTHER),
  models.Role.HUSBAND: (models.Role.HUSBAND_FATHER, models.Role.HUSBAND_MOTHER),
  models.Role.WIFE: (models.Role.WIFE_FATHER, models.Role.WIFE_MOTHER),
}

# Roles that imply sex
MALE_ROLES = {
  models.Role.HUSBAND,
  models.Role.FATHER,
  models.Role.HUSBAND_FATHER,
  models.Role.WIFE_FATHER,
}
FEMALE_ROLES = {
  models.Role.WIFE,
  models.Role.MOTHER,
  models.Role.HUSBAND_MOTHER,
  models.Role.WIFE_MOTHER,
}

EVENT_FACT_ROLES: dict[
  tuple[models.EventType, models.Role],
  type[models.RoleFact],
] = {
  (models.EventType.BIRTH, models.Role.CHILD): models.BirthFact,
  (models.EventType.DEATH, models.Role.DECEASED): models.DeathFact,
  (models.EventType.MARRIAGE, models.Role.HUSBAND): models.MarriageFact,
  (models.EventType.MARRIAGE, models.Role.WIFE): models.MarriageFact,
}

# Marriage parent role mappings: (target_role, source_role) -> (whose_parent, which_parent)
# whose_parent: "person" = look up parent of person_id, "spouse" = look up parent of spouse_id
# which_parent: "father" or "mother"
MARRIAGE_PARENT_MAP: dict[tuple[models.Role, models.Role], tuple[str, str]] = {
  (models.Role.HUSBAND, models.Role.HUSBAND_FATHER): ("person", "father"),
  (models.Role.HUSBAND, models.Role.HUSBAND_MOTHER): ("person", "mother"),
  (models.Role.HUSBAND, models.Role.WIFE_FATHER): ("spouse", "father"),
  (models.Role.HUSBAND, models.Role.WIFE_MOTHER): ("spouse", "mother"),
  (models.Role.WIFE, models.Role.WIFE_FATHER): ("person", "father"),
  (models.Role.WIFE, models.Role.WIFE_MOTHER): ("person", "mother"),
  (models.Role.WIFE, models.Role.HUSBAND_FATHER): ("spouse", "father"),
  (models.Role.WIFE, models.Role.HUSBAND_MOTHER): ("spouse", "mother"),
}


def create_graph(sources: list[models.Source]) -> models.Graph:
  graph = models.Graph(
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


def add_source(graph: models.Graph, source: models.Source) -> None:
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
  groom_id = role_map.get(models.Role.HUSBAND)
  bride_id = role_map.get(models.Role.WIFE)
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


def person_facts(graph: models.Graph, person_id: str) -> list[models.RoleFact]:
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


def person_names(graph: models.Graph, person_id: str) -> list[models.Name]:
  names: set[models.Name] = set()
  for fact in person_facts(graph, person_id):
    if isinstance(fact, models.NameFact):
      names.add(fact.value)
  return sorted(list(names), key=str)


def person_birth_years(graph: models.Graph, person_id: str) -> list[int]:
  years: set[int] = set()
  for fact in person_facts(graph, person_id):
    if isinstance(fact, models.BirthFact) and fact.value.date:
      years.add(fact.value.date.year)
  return sorted(years)


def person_birth_dates(graph: models.Graph, person_id: str) -> list[models.Date]:
  """Return all known birth dates for a person."""
  dates: list[models.Date] = []
  for fact in person_facts(graph, person_id):
    if isinstance(fact, models.BirthFact) and fact.value.date:
      dates.append(fact.value.date)
  return dates


def person_death_years(graph: models.Graph, person_id: str) -> list[int]:
  years: set[int] = set()
  for fact in person_facts(graph, person_id):
    if isinstance(fact, models.DeathFact) and fact.value.date:
      years.add(fact.value.date.year)
  return sorted(years)


def person_death_dates(graph: models.Graph, person_id: str) -> list[models.Date]:
  """Return all known death dates for a person."""
  dates: list[models.Date] = []
  for fact in person_facts(graph, person_id):
    if isinstance(fact, models.DeathFact) and fact.value.date:
      dates.append(fact.value.date)
  return dates


def person_marriage_dates(graph: models.Graph, person_id: str) -> list[models.Date]:
  """Return all known marriage dates for a person."""
  dates: list[models.Date] = []
  for fact in person_facts(graph, person_id):
    if isinstance(fact, models.MarriageFact) and fact.value.date:
      dates.append(fact.value.date)
  return dates


def person_datestamped_ages(graph: models.Graph, person_id: str) -> list[tuple[int, models.Date]]:
  """Return list of (age, event_date) tuples from age facts."""
  ages: list[tuple[int, models.Date]] = []
  for source in graph.source_map.get(person_id, []):
    person_roles = {role for role, pid in source.role_map.items() if pid == person_id}
    event_date = source.event.date if source.event else None
    if not event_date:
      continue
    for fact in source.role_facts:
      if isinstance(fact, models.AgeYearsFact) and fact.role in person_roles:
        ages.append((fact.value, event_date))
  return ages


def person_birth_places(graph: models.Graph, person_id: str) -> list[str]:
  """Return all known birth places for a person."""
  places: set[str] = set()
  for fact in person_facts(graph, person_id):
    if isinstance(fact, models.BirthFact) and fact.value.place:
      places.add(fact.value.place)
  return sorted(places)


def person_death_places(graph: models.Graph, person_id: str) -> list[str]:
  """Return all known death places for a person."""
  places: set[str] = set()
  for fact in person_facts(graph, person_id):
    if isinstance(fact, models.DeathFact) and fact.value.place:
      places.add(fact.value.place)
  return sorted(places)


def person_marriage_places(graph: models.Graph, person_id: str) -> list[str]:
  """Return all known marriage places for a person.

  Only returns places from marriages where the person is HUSBAND or WIFE,
  not from marriages where they appear as a parent.
  """
  places: set[str] = set()
  for fact in person_facts(graph, person_id):
    if isinstance(fact, models.MarriageFact) and fact.value.place:
      places.add(fact.value.place)
  return sorted(places)


def person_marriage_years(graph: models.Graph, person_id: str) -> list[int]:
  """Return all known marriage years for a person."""
  years: set[int] = set()
  for date in person_marriage_dates(graph, person_id):
    years.add(date.year)
  return sorted(years)


def person_places(graph: models.Graph, person_id: str) -> list[str]:
  """Return all known places (birth, marriage, death) for a person."""
  places: set[str] = set()
  for fact in person_facts(graph, person_id):
    if (
      isinstance(fact, (models.BirthFact, models.DeathFact, models.MarriageFact)) and fact.value.place
    ):
      places.add(fact.value.place)
  return sorted(places)


def validate_source(graph: models.Graph, source: models.Source) -> None:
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
  groom_id = role_map.get(models.Role.HUSBAND)
  bride_id = role_map.get(models.Role.WIFE)
  if groom_id and bride_id:
    existing_spouse_of_groom = graph.spouse_map.get(groom_id)
    if existing_spouse_of_groom and existing_spouse_of_groom != bride_id:
      raise ValueError(f"Spouse conflict for {groom_id}: existing {existing_spouse_of_groom}, new {bride_id}")

    existing_spouse_of_bride = graph.spouse_map.get(bride_id)
    if existing_spouse_of_bride and existing_spouse_of_bride != groom_id:
      raise ValueError(f"Spouse conflict for {bride_id}: existing {existing_spouse_of_bride}, new {groom_id}")


def person_search_names(
  graph: models.Graph,
  person_id: str,
  sex: models.Sex,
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
  if sex == models.Sex.MALE and child_id:
    child_names = person_names(graph, child_id)
    for name in child_names:
      last_names_set.add(name.last)
      if name.last not in target_last_names:
        child_extra_last_names.append(name.last)

  return full_names, list(last_names_set), child_extra_last_names


def person_sex_establishing_names(
  graph: models.Graph, person_id: str, expected_sex: models.Sex
) -> list[models.Name]:
  """Return names from sources that establish the expected sex for this person.

  Sex is established via:
  - Explicit SexFact matching expected_sex
  - Implied from role: HUSBAND/FATHER/HUSBAND_FATHER/WIFE_FATHER = male
                       WIFE/MOTHER/HUSBAND_MOTHER/WIFE_MOTHER = female

  Only returns names from sources where the established sex matches expected_sex.
  """
  names: list[models.Name] = []
  target_roles = MALE_ROLES if expected_sex == models.Sex.MALE else FEMALE_ROLES

  for source in graph.source_map.get(person_id, []):
    person_roles = {role for role, pid in source.role_map.items() if pid == person_id}

    # Check for explicit SexFact matching expected_sex
    has_explicit_sex = any(
      isinstance(fact, models.SexFact) and fact.role in person_roles and fact.value == expected_sex
      for fact in source.role_facts
    )

    # Check for implied sex from role matching expected_sex
    has_implied_sex = bool(person_roles & target_roles)

    if has_explicit_sex or has_implied_sex:
      # Get names from this source for the person's roles
      for fact in source.role_facts:
        if isinstance(fact, models.NameFact) and fact.role in person_roles:
          names.append(fact.value)

  return names


def _generate_person_id(graph: models.Graph) -> str:
  """Generate a new unique person ID."""
  next_id = graph.next_person_id
  object.__setattr__(graph, "next_person_id", next_id + 1)
  return f"person:{next_id}"


def _resolve_role_id(
  source_role: models.Role,
  target_role: models.Role,
  person_id: str,
  spouse_id: str | None,
  graph: models.Graph,
  source: models.Source,
) -> str | None:
  """Resolve a source role to a graph ID, None to generate new ID, or "" to skip."""
  # Target role maps to the person we searched for
  if source_role == target_role:
    return person_id

  # Parents of the target person
  if source_role == models.Role.FATHER:
    return graph.father_map.get(person_id)
  if source_role == models.Role.MOTHER:
    return graph.mother_map.get(person_id)

  # Spouse (for death/marriage) - check names match before reusing spouse_id
  if source_role in (models.Role.HUSBAND, models.Role.WIFE) and source_role != target_role:
    return _resolve_spouse_id(source_role, spouse_id, graph, source)

  # Marriage parent roles - use table-driven lookup
  mapping = MARRIAGE_PARENT_MAP.get((target_role, source_role))
  if mapping:
    whose_parent, which_parent = mapping
    lookup_id = person_id if whose_parent == "person" else spouse_id
    if not lookup_id:
      return None
    parent_map = graph.father_map if which_parent == "father" else graph.mother_map
    return parent_map.get(lookup_id)

  return None


def _resolve_spouse_id(
  source_role: models.Role,
  spouse_id: str | None,
  graph: models.Graph,
  source: models.Source,
) -> str | None:
  if not spouse_id:
    return None

  # Get source spouse name from role_facts
  source_spouse_name = None
  for fact in source.role_facts:
    if isinstance(fact, models.NameFact) and fact.role == source_role:
      source_spouse_name = fact.value
      break

  known_spouse_names = person_names(graph, spouse_id)

  # Check if source spouse matches known spouse
  if source_spouse_name and known_spouse_names:
    for known_name in known_spouse_names:
      if samish_name(source_spouse_name, known_name):
        return spouse_id

    # Names don't match - check if previous_spouse matches known spouse
    if source.previous_spouse:
      for known_name in known_spouse_names:
        if samish_name(source.previous_spouse, known_name):
          return ""  # Skip this role - previous spouse is the one we care about

    # Neither matches - return None to generate new person
    return None

  return spouse_id


def remap_role_ids(
  source: models.Source,
  person_id: str,
  role: models.Role,
  graph: models.Graph,
) -> models.Source:
  """Rewrite source.role_map to use graph IDs instead of local IDs.

  Args:
    source: The source with local IDs (from to_source).
    person_id: The graph ID of the target person.
    role: The role that the target person plays (CHILD, DECEASED, HUSBAND, WIFE).
    graph: The current graph (used to look up known relationships).

  Returns:
    A new Source with role_map containing graph IDs.
  """
  old_map = source.role_map
  new_map: dict[models.Role, str] = {}

  # Get spouse_id if we know it (needed for spouse's parents)
  spouse_id = graph.spouse_map.get(person_id)

  for source_role, _local_id in old_map.items():
    graph_id = _resolve_role_id(source_role, role, person_id, spouse_id, graph, source)
    if graph_id == "":
      continue  # Skip this role entirely
    new_map[source_role] = graph_id if graph_id else _generate_person_id(graph)

  return models.Source(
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


# Relationship accessors


def get_person_parents(
  graph: models.Graph, person_id: str
) -> tuple[str | None, str | None]:
  """Get (father_id, mother_id) for a person."""
  return graph.father_map.get(person_id), graph.mother_map.get(person_id)


def get_person_child(graph: models.Graph, person_id: str) -> str | None:
  """Get child_id for a person (the reference child in the tree)."""
  return graph.child_map.get(person_id)


# Source accessors


def get_person_event_source(
  graph: models.Graph,
  person_id: str,
  event_type: models.EventType,
  role: models.Role,
) -> models.Source | None:
  """Get the source where person has the specified role in the event type."""
  for source in graph.source_map.get(person_id, []):
    if source.event_type != event_type:
      continue
    if source.role_map.get(role) == person_id:
      return source
  return None


def get_couple_marriage_source(
  graph: models.Graph,
  husband_id: str,
  wife_id: str,
) -> models.Source | None:
  """Get the marriage source for a couple."""
  for source in graph.source_map.get(husband_id, []):
    if source.event_type != models.EventType.MARRIAGE:
      continue
    if (
      source.role_map.get(models.Role.HUSBAND) == husband_id
      and source.role_map.get(models.Role.WIFE) == wife_id
    ):
      return source
  return None


def url_exists(graph: models.Graph, url: str) -> bool:
  """Check if a URL already exists in any source in the graph."""
  for sources in graph.source_map.values():
    for source in sources:
      if source.urls and source.urls.get("openarchieven") == url:
        return True
  return False
