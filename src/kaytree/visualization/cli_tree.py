"""CLI tree visualization using Rich library."""

from rich.console import Console
from rich.tree import Tree

from kaytree.graph import querying
from kaytree.graph.models import (
  AgeYearsFact,
  Date,
  DatePlace,
  EventType,
  Graph,
  NameFact,
  Role,
  Source,
)

# Roles to show for each event type, based on the person's role in that event
BIRTH_ROLES = [Role.CHILD, Role.FATHER, Role.MOTHER]
DEATH_ROLES = [Role.DECEASED, Role.FATHER, Role.MOTHER]
MARRIAGE_HUSBAND_ROLES = [Role.HUSBAND, Role.HUSBAND_FATHER, Role.HUSBAND_MOTHER]
MARRIAGE_WIFE_ROLES = [Role.WIFE, Role.WIFE_FATHER, Role.WIFE_MOTHER]


def format_date(d: Date | None) -> str:
  """Format a date as 'YYYY-MM-DD' or partial."""
  if d is None:
    return ""
  if d.month and d.day:
    return f"{d.year}-{d.month:02d}-{d.day:02d}"
  if d.month:
    return f"{d.year}-{d.month:02d}"
  return str(d.year)


def format_dateplace(dp: DatePlace | None) -> str:
  """Format as 'date, place' or just one."""
  if dp is None:
    return ""
  parts = []
  if dp.date:
    parts.append(format_date(dp.date))
  if dp.place:
    parts.append(dp.place)
  return ", ".join(parts)


def person_display_name(graph: Graph, person_id: str) -> str:
  """Get the best display name for a person."""
  names = querying.person_names(graph, person_id)
  return str(names[0]) if names else f"[{person_id}]"


def get_roles_to_show(source: Source, person_id: str) -> list[Role]:
  """Get which roles to show for a source, filtered to this person's perspective."""
  if source.event_type == EventType.BIRTH:
    return BIRTH_ROLES
  if source.event_type == EventType.DEATH:
    return DEATH_ROLES
  if source.event_type == EventType.MARRIAGE:
    if source.role_map.get(Role.HUSBAND) == person_id:
      return MARRIAGE_HUSBAND_ROLES
    if source.role_map.get(Role.WIFE) == person_id:
      return MARRIAGE_WIFE_ROLES
  return list(source.role_map.keys())


def format_role_line(source: Source, role: Role) -> str | None:
  """Format a single role line: 'Father: Jan Jansen, 32yr'"""
  pid = source.role_map.get(role)
  if not pid:
    return None
  parts = [f"{role.value.replace('_', '.')}:"]
  for fact in source.role_facts:
    if fact.role == role:
      if isinstance(fact, NameFact):
        parts.append(str(fact.value))
      elif isinstance(fact, AgeYearsFact):
        parts.append(f"{fact.value}yr")
  return " ".join(parts) if len(parts) > 1 else None


def format_source_header(source: Source, graph: Graph, person_id: str) -> str:
  """Format source header: '[Marriage to Maria - 1875, Amsterdam]'"""
  dp = format_dateplace(source.event)
  if source.event_type == EventType.MARRIAGE:
    # Find spouse name
    spouse_role = Role.WIFE if source.role_map.get(Role.HUSBAND) == person_id else Role.HUSBAND
    spouse_id = source.role_map.get(spouse_role)
    spouse_name = person_display_name(graph, spouse_id) if spouse_id else "?"
    return f"[Marriage to {spouse_name} - {dp}]" if dp else f"[Marriage to {spouse_name}]"
  return f"[{source.event_type.value.title()} - {dp}]" if dp else f"[{source.event_type.value.title()}]"


def format_source_block(source: Source, graph: Graph, person_id: str, show_urls: bool) -> list[str]:
  """Format a source as multiple lines."""
  lines = [format_source_header(source, graph, person_id)]
  for role in get_roles_to_show(source, person_id):
    line = format_role_line(source, role)
    if line:
      lines.append(line)
  if show_urls:
    url = source.urls.get("openarchieven")
    if url:
      lines.append(f"url: {url}")
  return lines


def is_main_subject(source: Source, person_id: str) -> bool:
  """Check if person is the main subject of this source (not just mentioned)."""
  if source.event_type == EventType.BIRTH:
    return source.role_map.get(Role.CHILD) == person_id
  if source.event_type == EventType.DEATH:
    return source.role_map.get(Role.DECEASED) == person_id
  if source.event_type == EventType.MARRIAGE:
    return source.role_map.get(Role.HUSBAND) == person_id or source.role_map.get(Role.WIFE) == person_id
  return person_id in source.role_map.values()


def build_person_label(graph: Graph, person_id: str, prefix: str, show_urls: bool, has_children: bool) -> str:
  """Build person label with sources. Add | prefix to source lines if has_children."""
  name = person_display_name(graph, person_id)
  lines = [f"{prefix}: {name} \\[{person_id}]" if prefix else f"{name} \\[{person_id}]"]

  sources = [s for s in graph.source_map.get(person_id, []) if is_main_subject(s, person_id)]
  for source in sources:
    source_lines = format_source_block(source, graph, person_id, show_urls)
    if has_children:
      lines.append(f"│       {source_lines[0]}")
      for line in source_lines[1:]:
        lines.append(f"│           {line}")
    else:
      lines.append(f"        {source_lines[0]}")
      for line in source_lines[1:]:
        lines.append(f"            {line}")

  return "\n".join(lines)


def add_person_to_tree(
  parent: Tree, graph: Graph, person_id: str, prefix: str, visited: set[str], show_urls: bool
) -> None:
  """Add a person and their ancestors to the tree."""
  if person_id in visited:
    return
  visited.add(person_id)

  father_id = graph.father_map.get(person_id)
  mother_id = graph.mother_map.get(person_id)
  has_children = bool(father_id or mother_id)

  label = build_person_label(graph, person_id, prefix, show_urls, has_children)
  person_node = parent.add(label)

  if father_id:
    add_person_to_tree(person_node, graph, father_id, "Father", visited, show_urls)

  if mother_id:
    add_person_to_tree(person_node, graph, mother_id, "Mother", visited, show_urls)


def print_graph(graph: Graph, reference_id: str, show_urls: bool = True) -> None:
  """Print the ancestor tree starting from reference person."""
  console = Console()

  father_id = graph.father_map.get(reference_id)
  mother_id = graph.mother_map.get(reference_id)
  has_children = bool(father_id or mother_id)

  label = build_person_label(graph, reference_id, "", show_urls, has_children)
  tree = Tree(label)

  visited: set[str] = set()
  if father_id:
    add_person_to_tree(tree, graph, father_id, "Father", visited, show_urls)

  if mother_id:
    add_person_to_tree(tree, graph, mother_id, "Mother", visited, show_urls)

  console.print(tree)
