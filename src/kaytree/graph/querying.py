from collections import defaultdict

from kaytree.graph import models as graph_models

PARENT_ROLES: dict[graph_models.Role, tuple[graph_models.Role, graph_models.Role]] = {
  graph_models.Role.CHILD: (graph_models.Role.FATHER, graph_models.Role.MOTHER),
  graph_models.Role.GROOM: (graph_models.Role.GROOM_FATHER, graph_models.Role.GROOM_MOTHER),
  graph_models.Role.BRIDE: (graph_models.Role.BRIDE_FATHER, graph_models.Role.BRIDE_MOTHER),
}


def create_graph(sources: list[graph_models.SourceRecord]) -> graph_models.Graph:
  person_sources: dict[str, list[graph_models.SourceRecord]] = defaultdict(list)
  person_parents: dict[str, tuple[str | None, str | None]] = {}
  person_children: dict[str, list[str]] = defaultdict(list)

  for source in sources:
    role_map = source.role_map

    for _, person_id in role_map.items():
      person_sources[person_id].append(source)

    for child_role, (father_role, mother_role) in PARENT_ROLES.items():
      child_id = role_map.get(child_role)
      if child_id is None:
        continue

      father_id = role_map.get(father_role)
      mother_id = role_map.get(mother_role)

      if father_id is None and mother_id is None:
        continue

      # Update person_parents (merge with existing)
      existing = person_parents.get(child_id, (None, None))
      person_parents[child_id] = (father_id or existing[0], mother_id or existing[1])

      # Update person_children
      if father_id and child_id not in person_children[father_id]:
        person_children[father_id].append(child_id)
      if mother_id and child_id not in person_children[mother_id]:
        person_children[mother_id].append(child_id)

  return graph_models.Graph(
    sources=sources,
    _person_sources=dict(person_sources),
    _person_parents=person_parents,
    _person_children=dict(person_children),
  )


def person_facts(graph: graph_models.Graph, person_id: str) -> list[graph_models.RoleFact]:
  facts = []
  for source in graph._person_sources.get(person_id, []):
    person_roles = {role for role, pid in source.role_map.items() if pid == person_id}
    for fact in source.role_facts:
      if fact.role in person_roles:
        facts.append(fact)
  return facts


def person_names(graph: graph_models.Graph, person_id: str) -> list[str]:
  names: set[str] = set()
  for fact in person_facts(graph, person_id):
    if isinstance(fact, graph_models.NameFact):
      names.add(fact.value)
  return sorted(list(names))


def person_parents(graph: graph_models.Graph, person_id: str) -> tuple[str | None, str | None]:
  return graph._person_parents.get(person_id, (None, None))


def person_children(graph: graph_models.Graph, person_id: str) -> list[str]:
  return graph._person_children.get(person_id, [])


def person_child(graph: graph_models.Graph, person_id: str) -> str | None:
  children = graph._person_children.get(person_id, [])
  return children[0] if children else None
