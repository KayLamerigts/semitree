import json
from dataclasses import dataclass, field
from itertools import product

from kaytree.graph import models as graph_models
from kaytree.graph import querying as graph_querying
from kaytree.oa import api as oa_api
from kaytree.oa import parsing as oa_parsing

# Cache of rejected sources: (person_id, event_type, source_id) -> rejection reasons
RejectionCache = dict[tuple[str, graph_models.EventType, str], list[str]]


@dataclass
class QueryParams:
  """Parameters for a single API query."""

  name: str
  record_type: str | None
  relation_type: str | None
  year_start: int | None
  year_end: int | None


@dataclass
class PersonSearchContext:
  """Known facts about a single person for search/validation."""

  names: list[graph_models.Name] = field(default_factory=list)
  birth_years: list[int] = field(default_factory=list)
  death_years: list[int] = field(default_factory=list)
  datestamped_ages: list[tuple[int, graph_models.Date]] = field(default_factory=list)


@dataclass
class SearchContext:
  """Full context for searching a person's records."""

  target_event: graph_models.EventType
  target_role: graph_models.Role

  target: PersonSearchContext
  father: PersonSearchContext | None = None
  mother: PersonSearchContext | None = None
  spouse: PersonSearchContext | None = None
  spouse_father: PersonSearchContext | None = None
  spouse_mother: PersonSearchContext | None = None
  child: PersonSearchContext | None = None


def create_person_context(graph: graph_models.Graph, person_id: str) -> PersonSearchContext:
  """Build a PersonSearchContext from all known facts about a person."""
  return PersonSearchContext(
    names=graph_querying.person_names(graph, person_id),
    birth_years=graph_querying.person_birth_years(graph, person_id),
    death_years=graph_querying.person_death_years(graph, person_id),
    datestamped_ages=graph_querying.person_datestamped_ages(graph, person_id),
  )


def create_context(
  graph: graph_models.Graph,
  person_id: str,
  event_type: graph_models.EventType,
  role: graph_models.Role,
) -> SearchContext:
  """Build a SearchContext from all known facts about a person."""
  ctx = SearchContext(
    target_event=event_type,
    target_role=role,
    target=create_person_context(graph, person_id),
  )

  if father_id := graph.father_map.get(person_id):
    ctx.father = create_person_context(graph, father_id)

  if mother_id := graph.mother_map.get(person_id):
    ctx.mother = create_person_context(graph, mother_id)

  if spouse_id := graph.spouse_map.get(person_id):
    ctx.spouse = create_person_context(graph, spouse_id)
    if spouse_father_id := graph.father_map.get(spouse_id):
      ctx.spouse_father = create_person_context(graph, spouse_father_id)
    if spouse_mother_id := graph.mother_map.get(spouse_id):
      ctx.spouse_mother = create_person_context(graph, spouse_mother_id)

  if child_id := graph.child_map.get(person_id):
    ctx.child = create_person_context(graph, child_id)

  return ctx


def create_query_params(ctx: SearchContext) -> list[QueryParams]:
  """Generate all query variants from a SearchContext, ordered by strictness."""
  record_types = oa_parsing.KNOWN_RECORD_TYPES.get(ctx.target_event, []) + [None]
  relation_types = oa_parsing.KNOWN_QUERY_RELATIONS.get(ctx.target_role, []) + [None]

  full_names = [(str(name), True) for name in ctx.target.names]
  unique_last_names = list({name.last for name in ctx.target.names})
  last_names = [(last, False) for last in unique_last_names]
  names = full_names + last_names

  year_start, year_end = infer_year_range(ctx)

  variants: list[tuple[int, QueryParams]] = []
  for (name, is_full), record_type, relation_type in product(names, record_types, relation_types):
    strictness = sum([is_full, record_type is not None, relation_type is not None])
    params = QueryParams(
      name=name,
      record_type=record_type,
      relation_type=relation_type,
      year_start=year_start,
      year_end=year_end,
    )
    variants.append((strictness, params))

  variants.sort(key=lambda x: -x[0])
  return [params for _, params in variants]


def infer_year_range(ctx: SearchContext) -> tuple[int | None, int | None]:
  """Infer year range for searching based on known facts."""
  # TODO: implement year range inference
  return None, None


def validate_source(source: graph_models.Source, ctx: SearchContext) -> tuple[bool, list[str]]:
  """Check if source matches SearchContext. Returns (valid, rejection_reasons)."""
  reasons: list[str] = []

  if ctx.target_event == graph_models.EventType.BIRTH:
    reasons.extend(validate_parent_names(source, ctx))
  elif ctx.target_event == graph_models.EventType.DEATH:
    reasons.extend(validate_spouse_name(source, ctx))
    reasons.extend(validate_age(source, ctx))
  elif ctx.target_event == graph_models.EventType.MARRIAGE:
    reasons.extend(validate_spouse_name(source, ctx))
    reasons.extend(validate_spouse_parent_names(source, ctx))

  return len(reasons) == 0, reasons


def validate_parent_names(source: graph_models.Source, ctx: SearchContext) -> list[str]:
  """Check if source's parent names match expected names."""
  reasons: list[str] = []

  if ctx.father and ctx.father.names:
    father_roles = [graph_models.Role.FATHER, graph_models.Role.HUSBAND_FATHER, graph_models.Role.WIFE_FATHER]
    source_father_names = extract_names_for_roles(source, father_roles)
    if source_father_names and not names_match(source_father_names, ctx.father.names):
      reasons.append(f"father name mismatch: {source_father_names} vs {ctx.father.names}")

  if ctx.mother and ctx.mother.names:
    mother_roles = [graph_models.Role.MOTHER, graph_models.Role.HUSBAND_MOTHER, graph_models.Role.WIFE_MOTHER]
    source_mother_names = extract_names_for_roles(source, mother_roles)
    if source_mother_names and not names_match(source_mother_names, ctx.mother.names):
      reasons.append(f"mother name mismatch: {source_mother_names} vs {ctx.mother.names}")

  return reasons


def validate_spouse_name(source: graph_models.Source, ctx: SearchContext) -> list[str]:
  """Check if source's spouse name matches expected names."""
  if not ctx.spouse or not ctx.spouse.names:
    return []

  # Determine spouse role based on target role
  if ctx.target_role == graph_models.Role.HUSBAND:
    spouse_role = graph_models.Role.WIFE
  elif ctx.target_role == graph_models.Role.WIFE:
    spouse_role = graph_models.Role.HUSBAND
  else:
    # For non-marriage events (death), check both
    spouse_role = None

  if spouse_role:
    source_spouse_names = extract_names_for_roles(source, [spouse_role])
  else:
    source_spouse_names = extract_names_for_roles(source, [graph_models.Role.HUSBAND, graph_models.Role.WIFE])

  if source_spouse_names and not names_match(source_spouse_names, ctx.spouse.names):
    return [f"spouse name mismatch: {source_spouse_names} vs {ctx.spouse.names}"]

  return []


def validate_spouse_parent_names(source: graph_models.Source, ctx: SearchContext) -> list[str]:
  """Check if source's spouse's parent names match expected names (for marriage records)."""
  reasons: list[str] = []

  # Determine spouse's parent roles based on target role
  if ctx.target_role == graph_models.Role.HUSBAND:
    spouse_father_role = graph_models.Role.WIFE_FATHER
    spouse_mother_role = graph_models.Role.WIFE_MOTHER
  elif ctx.target_role == graph_models.Role.WIFE:
    spouse_father_role = graph_models.Role.HUSBAND_FATHER
    spouse_mother_role = graph_models.Role.HUSBAND_MOTHER
  else:
    return reasons

  if ctx.spouse_father and ctx.spouse_father.names:
    source_names = extract_names_for_roles(source, [spouse_father_role])
    if source_names and not names_match(source_names, ctx.spouse_father.names):
      reasons.append(f"spouse father name mismatch: {source_names} vs {ctx.spouse_father.names}")

  if ctx.spouse_mother and ctx.spouse_mother.names:
    source_names = extract_names_for_roles(source, [spouse_mother_role])
    if source_names and not names_match(source_names, ctx.spouse_mother.names):
      reasons.append(f"spouse mother name mismatch: {source_names} vs {ctx.spouse_mother.names}")

  return reasons


def validate_age(source: graph_models.Source, ctx: SearchContext) -> list[str]:
  """Check if source's age is consistent with known birth years."""
  # TODO: implement age validation
  return []


def extract_names_for_roles(source: graph_models.Source, roles: list[graph_models.Role]) -> list[graph_models.Name]:
  """Extract names from source for any of the given roles."""
  names: list[graph_models.Name] = []
  for fact in source.role_facts:
    if isinstance(fact, graph_models.NameFact) and fact.role in roles:
      names.append(fact.value)
  return names


def names_match(source_names: list[graph_models.Name], expected_names: list[graph_models.Name]) -> bool:
  """Check if any source name matches any expected name."""
  # TODO: implement fuzzy matching
  for sn in source_names:
    for en in expected_names:
      if sn.last == en.last:  # Simple last name match for now
        return True
  return False


def search_event_with_role(
  graph: graph_models.Graph,
  cache: RejectionCache,
  person_id: str,
  event_type: graph_models.EventType,
  role: graph_models.Role,
) -> graph_models.Source | None:
  """Search OA API for an event with a specific role. Returns the source if found."""
  ctx = create_context(graph, person_id, event_type, role)
  query_params_list = create_query_params(ctx)

  for params in query_params_list:
    _, response = oa_api.search(
      name=params.name,
      record_type=params.record_type,
      relation_type=params.relation_type,
      year_start=params.year_start,
      year_end=params.year_end,
    )
    results = json.loads(response)
    records = results.get("record", [])

    for record in records:
      archive = record.get("archive")
      identifier = record.get("identifier")
      if not archive or not identifier:
        continue

      record_id = f"{archive}:{identifier}"
      cache_key = (person_id, event_type, record_id)

      if cache_key in cache:
        continue

      # Fetch full record
      url, record_response = oa_api.show(archive, identifier)
      source = oa_parsing.to_source(archive, identifier, url, record_response)

      # Validate
      valid, reasons = validate_source(source, ctx)
      if valid:
        return source

      cache[cache_key] = reasons

  return None
