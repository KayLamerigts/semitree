from collections import deque
from pathlib import Path

from gedcom.element.individual import IndividualElement
from gedcom.parser import Parser

from kaytree.graph.models import (
  Date,
  DatePlace,
  EventType,
  Name,
  NameFact,
  Role,
  SourceRecord,
  SourceSource,
)


def load(path: Path, reference_id: str, num_generations: int) -> list[SourceRecord]:
  """Load a GEDCOM file and extract sources for ancestors up to num_generations."""
  parser = Parser()
  parser.parse_file(str(path))

  elements = parser.get_element_dictionary()
  reference = elements.get(reference_id)
  if reference is None:
    raise ValueError(f"Reference person {reference_id} not found in GEDCOM")

  # BFS to collect ancestors up to num_generations
  person_ids: set[str] = set()
  queue: deque[tuple[str, int]] = deque([(reference_id, 0)])

  while queue:
    person_id, generation = queue.popleft()
    if person_id in person_ids:
      continue
    if generation > num_generations:
      continue

    person_ids.add(person_id)
    individual = elements.get(person_id)
    if not isinstance(individual, IndividualElement):
      continue

    # Find parents via family
    for family in parser.get_families(individual, "FAMC"):
      for parent in parser.get_family_members(family, "FAMILY_MEMBERS_TYPE_PARENTS"):
        if isinstance(parent, IndividualElement):
          queue.append((parent.get_pointer(), generation + 1))

  # Create sources for each person
  sources: list[SourceRecord] = []
  for person_id in person_ids:
    individual = elements.get(person_id)
    if not isinstance(individual, IndividualElement):
      continue

    sources.extend(_create_person_sources(parser, individual, elements))

  return sources


def _create_person_sources(
  parser: Parser,
  individual: IndividualElement,
  elements: dict,
) -> list[SourceRecord]:
  """Create SourceRecords for a person's birth (with parents)."""
  sources: list[SourceRecord] = []
  person_id = individual.get_pointer()

  # Get name
  given_name, surname = individual.get_name()
  name = Name(first=given_name.strip() if given_name else "", last=surname.strip() if surname else "")

  # Get birth data
  birth_date, birth_place, _ = individual.get_birth_data()
  birth_event = _parse_date_place(birth_date, birth_place)

  # Find parents
  role_map: dict[Role, str] = {Role.CHILD: person_id}
  role_facts: list[NameFact] = [NameFact(role=Role.CHILD, value=name)]

  for family in parser.get_families(individual, "FAMC"):
    for parent in parser.get_family_members(family, "FAMILY_MEMBERS_TYPE_HUSBAND"):
      if isinstance(parent, IndividualElement):
        father_id = parent.get_pointer()
        role_map[Role.FATHER] = father_id
        father_given, father_surname = parent.get_name()
        role_facts.append(
          NameFact(
            role=Role.FATHER,
            value=Name(
              first=father_given.strip() if father_given else "", last=father_surname.strip() if father_surname else ""
            ),
          )
        )

    for parent in parser.get_family_members(family, "FAMILY_MEMBERS_TYPE_WIFE"):
      if isinstance(parent, IndividualElement):
        mother_id = parent.get_pointer()
        role_map[Role.MOTHER] = mother_id
        mother_given, mother_surname = parent.get_name()
        role_facts.append(
          NameFact(
            role=Role.MOTHER,
            value=Name(
              first=mother_given.strip() if mother_given else "", last=mother_surname.strip() if mother_surname else ""
            ),
          )
        )

  sources.append(
    SourceRecord(
      source_id=f"gedcom:{person_id}:birth",
      event_type=EventType.BIRTH,
      urls={},
      metadata={"gedcom_id": person_id},
      role_map=role_map,
      role_facts=role_facts,
      event=birth_event,
      source_source=SourceSource.MANUAL,
    )
  )

  return sources


def _parse_date_place(date_str: str, place_str: str) -> DatePlace | None:
  """Parse GEDCOM date and place strings into DatePlace."""
  date = _parse_date(date_str) if date_str else None
  place = place_str.strip() if place_str else None

  if date is None and place is None:
    return None
  return DatePlace(date=date, place=place)


def _parse_date(date_str: str) -> Date | None:
  """Parse a GEDCOM date string into a Date object."""
  if not date_str:
    return None

  # GEDCOM dates can be: "1 JAN 1900", "JAN 1900", "1900", "ABT 1900", etc.
  parts = date_str.upper().split()

  # Remove qualifiers like ABT, BEF, AFT, etc.
  qualifiers = {"ABT", "BEF", "AFT", "EST", "CAL", "FROM", "TO", "BET", "AND"}
  parts = [p for p in parts if p not in qualifiers]

  if not parts:
    return None

  months = {
    "JAN": 1,
    "FEB": 2,
    "MAR": 3,
    "APR": 4,
    "MAY": 5,
    "JUN": 6,
    "JUL": 7,
    "AUG": 8,
    "SEP": 9,
    "OCT": 10,
    "NOV": 11,
    "DEC": 12,
  }

  year = None
  month = None
  day = None

  for part in parts:
    if part in months:
      month = months[part]
    elif part.isdigit():
      num = int(part)
      if num > 31:
        year = num
      elif day is None:
        day = num

  if year is None:
    return None

  return Date(year=year, month=month, day=day)
