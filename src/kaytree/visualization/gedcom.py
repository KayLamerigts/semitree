"""GEDCOM export for family tree data."""

from pathlib import Path

from kaytree.graph import querying
from kaytree.graph.models import (
  BirthFact,
  Date,
  DeathFact,
  Graph,
  MarriageFact,
  Name,
  Sex,
  SexFact,
)

# Month names for GEDCOM date format
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def _format_date(date: Date) -> str:
  """Convert Date to GEDCOM format: '2 MAR 1962' or 'MAR 1962' or '1962'."""
  parts = []
  if date.day:
    parts.append(str(date.day))
  if date.month:
    parts.append(MONTHS[date.month - 1])
  parts.append(str(date.year))
  return " ".join(parts)


def _format_name_gedcom(name: Name) -> str:
  """Format name as 'First [Second] /[prefix ]Last/' for GEDCOM."""
  parts = [name.first]
  if name.second:
    parts.append(name.second)

  # Surname with prefix goes inside slashes
  surname_parts = []
  if name.prefix:
    surname_parts.append(name.prefix)
  surname_parts.append(name.last)
  parts.append("/" + " ".join(surname_parts) + "/")

  return " ".join(parts)


def _get_person_sex(graph: Graph, person_id: str) -> str | None:
  """Infer sex from roles (M/F) or explicit SexFact."""
  # Check for explicit SexFact
  for fact in querying.person_facts(graph, person_id):
    if isinstance(fact, SexFact):
      return "M" if fact.value == Sex.MALE else "F"

  # Infer from roles
  for source in graph.source_map.get(person_id, []):
    for role, pid in source.role_map.items():
      if pid == person_id:
        if role in querying.MALE_ROLES:
          return "M"
        if role in querying.FEMALE_ROLES:
          return "F"

  return None


def _get_person_birth(graph: Graph, person_id: str) -> tuple[Date | None, str | None]:
  """Get birth date and place for a person."""
  for fact in querying.person_facts(graph, person_id):
    if isinstance(fact, BirthFact):
      return fact.value.date, fact.value.place
  return None, None


def _get_person_death(graph: Graph, person_id: str) -> tuple[Date | None, str | None]:
  """Get death date and place for a person."""
  for fact in querying.person_facts(graph, person_id):
    if isinstance(fact, DeathFact):
      return fact.value.date, fact.value.place
  return None, None


def _get_person_marriage(graph: Graph, person_id: str) -> tuple[Date | None, str | None]:
  """Get marriage date and place for a person."""
  for fact in querying.person_facts(graph, person_id):
    if isinstance(fact, MarriageFact):
      return fact.value.date, fact.value.place
  return None, None


def _collect_previous_spouses(graph: Graph) -> dict[str, list[Name]]:
  """Collect previous spouse names from 'weduwe/weduwnaar van' references.

  Returns mapping of person_id -> list of previous spouse names.
  """
  from kaytree.graph.models import Role

  previous_spouses: dict[str, list[Name]] = {}
  # Roles that indicate the person the previous_spouse applies to
  applicable_roles = querying.MALE_ROLES | querying.FEMALE_ROLES | {Role.DECEASED}

  for source in graph.sources:
    if source.previous_spouse:
      # Find which person this applies to (usually deceased or one of the spouses)
      for role, person_id in source.role_map.items():
        if role in applicable_roles:
          if person_id not in previous_spouses:
            previous_spouses[person_id] = []
          if source.previous_spouse not in previous_spouses[person_id]:
            previous_spouses[person_id].append(source.previous_spouse)
          break
  return previous_spouses


def _build_header() -> list[str]:
  """Build GEDCOM header."""
  return [
    "0 HEAD",
    "1 SOUR Kaytree",
    "2 NAME Kaytree Family Tree Builder",
    "1 GEDC",
    "2 VERS 5.5.1",
    "2 FORM LINEAGE-LINKED",
    "1 CHAR UTF-8",
  ]


def _build_sources(graph: Graph) -> tuple[dict[str, str], list[str]]:
  """Build SOUR records for all sources.

  Returns (source_id -> xref mapping, gedcom lines).
  """
  source_xrefs: dict[str, str] = {}
  lines: list[str] = []

  for idx, source in enumerate(graph.sources, start=1):
    xref = f"@S{idx}@"
    source_xrefs[source.source_id] = xref

    lines.append(f"0 {xref} SOUR")
    lines.append(f"1 TITL {source.event_type.value.capitalize()} record")

    # Add URL if available
    for url_type, url in source.urls.items():
      lines.append(f"1 _URL {url}")

  return source_xrefs, lines


def _build_families(
  graph: Graph,
  person_xrefs: dict[str, str],
  previous_spouses: dict[str, list[Name]],
) -> tuple[dict[str, str], dict[str, list[str]], list[str]]:
  """Build FAM records from spouse_map.

  Returns:
    - person_id -> family xref (as spouse) mapping
    - person_id -> list of family xrefs (as child) mapping
    - gedcom lines
  """
  lines: list[str] = []
  person_fams: dict[str, str] = {}  # person -> family they're spouse in
  person_famc: dict[str, list[str]] = {}  # person -> families they're child in

  # Track couples we've already processed
  processed_couples: set[tuple[str, str]] = set()
  family_idx = 1

  # Build families from spouse_map
  for person_id, spouse_id in graph.spouse_map.items():
    # Normalize couple order to avoid duplicates
    couple = tuple(sorted([person_id, spouse_id]))
    if couple in processed_couples:
      continue
    processed_couples.add(couple)

    xref = f"@F{family_idx}@"
    family_idx += 1

    # Determine husband/wife based on sex
    sex1 = _get_person_sex(graph, person_id)
    if sex1 == "M":
      husb_id, wife_id = person_id, spouse_id
    else:
      husb_id, wife_id = spouse_id, person_id

    lines.append(f"0 {xref} FAM")
    if husb_id in person_xrefs:
      lines.append(f"1 HUSB {person_xrefs[husb_id]}")
      person_fams[husb_id] = xref
    if wife_id in person_xrefs:
      lines.append(f"1 WIFE {person_xrefs[wife_id]}")
      person_fams[wife_id] = xref

    # Find children of this couple
    for child_id in graph.source_map.keys():
      father = graph.father_map.get(child_id)
      mother = graph.mother_map.get(child_id)
      if (father == husb_id and mother == wife_id) or (father == wife_id and mother == husb_id):
        if child_id in person_xrefs:
          lines.append(f"1 CHIL {person_xrefs[child_id]}")
          if child_id not in person_famc:
            person_famc[child_id] = []
          person_famc[child_id].append(xref)

    # Add marriage info
    marr_date, marr_place = _get_person_marriage(graph, husb_id)
    if not marr_date and not marr_place:
      marr_date, marr_place = _get_person_marriage(graph, wife_id)
    if marr_date or marr_place:
      lines.append("1 MARR")
      if marr_date:
        lines.append(f"2 DATE {_format_date(marr_date)}")
      if marr_place:
        lines.append(f"2 PLAC {marr_place}")

  # Handle children with only one known parent (create partial family)
  for child_id in graph.source_map.keys():
    if child_id in person_famc:
      continue  # Already assigned to a family

    father = graph.father_map.get(child_id)
    mother = graph.mother_map.get(child_id)

    if father or mother:
      xref = f"@F{family_idx}@"
      family_idx += 1

      lines.append(f"0 {xref} FAM")
      if father and father in person_xrefs:
        lines.append(f"1 HUSB {person_xrefs[father]}")
        person_fams[father] = xref
      if mother and mother in person_xrefs:
        lines.append(f"1 WIFE {person_xrefs[mother]}")
        person_fams[mother] = xref
      if child_id in person_xrefs:
        lines.append(f"1 CHIL {person_xrefs[child_id]}")
        if child_id not in person_famc:
          person_famc[child_id] = []
        person_famc[child_id].append(xref)

  return person_fams, person_famc, lines


def _build_individuals(
  graph: Graph,
  source_xrefs: dict[str, str],
  person_fams: dict[str, str],
  person_famc: dict[str, list[str]],
  previous_spouses: dict[str, list[Name]],
) -> tuple[dict[str, str], list[str]]:
  """Build INDI records for all persons.

  Returns (person_id -> xref mapping, gedcom lines).
  """
  person_xrefs: dict[str, str] = {}
  lines: list[str] = []

  # Get all person IDs from source_map
  person_ids = list(graph.source_map.keys())

  for idx, person_id in enumerate(person_ids, start=1):
    xref = f"@I{idx}@"
    person_xrefs[person_id] = xref

    lines.append(f"0 {xref} INDI")

    # Names
    names = querying.person_names(graph, person_id)
    if names:
      primary_name = names[0]
      lines.append(f"1 NAME {_format_name_gedcom(primary_name)}")

      # Alternative names as notes
      if len(names) > 1:
        alt_names = ", ".join(str(n) for n in names[1:])
        lines.append(f"1 NOTE Alternative names: {alt_names}")

    # Sex
    sex = _get_person_sex(graph, person_id)
    if sex:
      lines.append(f"1 SEX {sex}")

    # Birth
    birth_date, birth_place = _get_person_birth(graph, person_id)
    birth_dates = querying.person_birth_dates(graph, person_id)
    if birth_date or birth_place:
      lines.append("1 BIRT")
      if birth_date:
        lines.append(f"2 DATE {_format_date(birth_date)}")
      if birth_place:
        lines.append(f"2 PLAC {birth_place}")
      # Add source reference
      for source in graph.source_map.get(person_id, []):
        if source.source_id in source_xrefs:
          for role, pid in source.role_map.items():
            if pid == person_id and isinstance(
              next((f for f in querying.person_facts(graph, person_id) if isinstance(f, BirthFact)), None),
              BirthFact,
            ):
              lines.append(f"2 SOUR {source_xrefs[source.source_id]}")
              break

    # Alternative birth dates as notes
    if len(birth_dates) > 1:
      alt_dates = ", ".join(_format_date(d) for d in birth_dates[1:])
      lines.append(f"1 NOTE Alternative birth dates: {alt_dates}")

    # Death
    death_date, death_place = _get_person_death(graph, person_id)
    death_dates = querying.person_death_dates(graph, person_id)
    if death_date or death_place:
      lines.append("1 DEAT")
      if death_date:
        lines.append(f"2 DATE {_format_date(death_date)}")
      if death_place:
        lines.append(f"2 PLAC {death_place}")

    # Alternative death dates as notes
    if len(death_dates) > 1:
      alt_dates = ", ".join(_format_date(d) for d in death_dates[1:])
      lines.append(f"1 NOTE Alternative death dates: {alt_dates}")

    # Previous spouse notes
    if person_id in previous_spouses:
      for prev_spouse in previous_spouses[person_id]:
        lines.append(f"1 NOTE Previously married to {prev_spouse} (deceased)")

    # Family as child
    if person_id in person_famc:
      for fam_xref in person_famc[person_id]:
        lines.append(f"1 FAMC {fam_xref}")

    # Family as spouse
    if person_id in person_fams:
      lines.append(f"1 FAMS {person_fams[person_id]}")

  return person_xrefs, lines


def export_gedcom(graph: Graph, output_path: Path) -> None:
  """Export graph to GEDCOM format.

  GEDCOM is the standard file format for genealogy data interchange.
  """
  lines: list[str] = []

  # Header
  lines.extend(_build_header())

  # Build sources first
  source_xrefs, source_lines = _build_sources(graph)

  # Collect previous spouses
  previous_spouses = _collect_previous_spouses(graph)

  # Build individuals first to get xrefs
  # We need a two-pass approach: first assign xrefs, then build with family refs
  person_xrefs: dict[str, str] = {}
  for idx, person_id in enumerate(graph.source_map.keys(), start=1):
    person_xrefs[person_id] = f"@I{idx}@"

  # Build families (needs person xrefs)
  person_fams, person_famc, family_lines = _build_families(graph, person_xrefs, previous_spouses)

  # Build individuals (needs family xrefs)
  _, individual_lines = _build_individuals(graph, source_xrefs, person_fams, person_famc, previous_spouses)

  # Assemble in order
  lines.extend(source_lines)
  lines.extend(individual_lines)
  lines.extend(family_lines)

  # Trailer
  lines.append("0 TRLR")

  # Write file
  output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
