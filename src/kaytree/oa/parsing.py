from kaytree.graph.models import (
  AgeYearsFact,
  BirthDateFact,
  BirthPlaceFact,
  Date,
  EventType,
  NameFact,
  OccupationFact,
  Role,
  RoleFact,
  Sex,
  SexFact,
  SourceRecord,
)
from kaytree.oa.api import ShowResult

# Known API source values (lowercase) -> our EventType
KNOWN_SOURCES: dict[EventType, list[str]] = {
  EventType.BIRTH: ["bs geboorte"],
  EventType.DEATH: ["bs overlijden"],
  EventType.MARRIAGE: ["bs huwelijk"],
}

# Known API event values (lowercase) -> our EventType
KNOWN_EVENTS: dict[EventType, list[str]] = {
  EventType.BIRTH: ["geboorte"],
  EventType.DEATH: ["overlijden"],
  EventType.MARRIAGE: ["huwelijk"],
}

# Known API relation values (lowercase) -> our Role
KNOWN_RELATIONS: dict[Role, list[str]] = {
  Role.CHILD: ["kind"],
  Role.FATHER: ["vader"],
  Role.MOTHER: ["moeder"],
  Role.DECEASED: ["overledene"],
  Role.GROOM: ["bruidegom"],
  Role.BRIDE: ["bruid"],
  Role.GROOM_FATHER: ["vader van de bruidegom"],
  Role.GROOM_MOTHER: ["moeder van de bruidegom"],
  Role.BRIDE_FATHER: ["vader van de bruid"],
  Role.BRIDE_MOTHER: ["moeder van de bruid"],
}

# Known API gender values (lowercase) -> our Sex
KNOWN_SEXES: dict[Sex, list[str]] = {
  Sex.MALE: ["man"],
  Sex.FEMALE: ["vrouw"],
}


def _lookup_event_type(value: str) -> EventType | None:
  """Lookup event type from a known source or event value."""
  normalized = value.lower()
  for event_type, values in KNOWN_SOURCES.items():
    if normalized in values:
      return event_type
  for event_type, values in KNOWN_EVENTS.items():
    if normalized in values:
      return event_type
  return None


def _lookup_role(value: str) -> Role | None:
  """Lookup role from a known relation value."""
  normalized = value.lower()
  for role, values in KNOWN_RELATIONS.items():
    if normalized in values:
      return role
  return None


def _lookup_sex(value: str) -> Sex | None:
  """Lookup sex from a known gender value."""
  normalized = value.lower()
  for sex, values in KNOWN_SEXES.items():
    if normalized in values:
      return sex
  return None


def _parse_date(date_dict: dict) -> Date | None:
  """Parse a date dict with Year, Month, Day keys."""
  if not date_dict:
    return None
  year = date_dict.get("Year")
  if not year:
    return None
  return Date(
    year=int(year),
    month=int(date_dict["Month"]) if date_dict.get("Month") else None,
    day=int(date_dict["Day"]) if date_dict.get("Day") else None,
  )


def _parse_name(person_name: dict) -> str:
  """Parse a PersonName dict into a full name string."""
  parts = []
  if first := person_name.get("PersonNameFirstName"):
    parts.append(first)
  if prefix := person_name.get("PersonNamePrefixLastName"):
    parts.append(prefix)
  if last := person_name.get("PersonNameLastName"):
    parts.append(last)
  return " ".join(parts)


def _extract_person_facts(person: dict, role: Role) -> list[RoleFact]:
  """Extract all facts from a person dict for the given role."""
  facts: list[RoleFact] = []

  # Name
  if person_name := person.get("PersonName"):
    name = _parse_name(person_name)
    if name:
      facts.append(NameFact(role=role, value=name))

  # Sex
  if gender := person.get("Gender"):
    sex = _lookup_sex(gender)
    if sex:
      facts.append(SexFact(role=role, value=sex))

  # Age
  if age := person.get("Age"):
    if years := age.get("PersonAgeYears"):
      facts.append(AgeYearsFact(role=role, value=int(years)))

  # Birth date
  if birth_date := person.get("BirthDate"):
    date = _parse_date(birth_date)
    if date:
      facts.append(BirthDateFact(role=role, value=date))

  # Birth place
  if birth_place := person.get("BirthPlace"):
    if place := birth_place.get("Place"):
      facts.append(BirthPlaceFact(role=role, value=place))

  # Occupation
  if profession := person.get("Profession"):
    facts.append(OccupationFact(role=role, value=profession))

  return facts


def to_source(result: ShowResult) -> SourceRecord:
  """Convert an OpenArchieven API response to a SourceRecord."""
  record = result.record
  params = result.params

  # Build source_id from archive:identifier
  source_id = f"{params['archive']}:{params['identifier']}"

  # Determine event type from Source.SourceType or Event.EventType
  event_type = None
  if source := record.get("Source"):
    if source_type := source.get("SourceType"):
      event_type = _lookup_event_type(source_type)
  if not event_type:
    if event := record.get("Event"):
      if event_type_str := event.get("EventType"):
        event_type = _lookup_event_type(event_type_str)
  if not event_type:
    raise ValueError(f"Unknown event type in record: {source_id}")

  # Extract event date and place
  event_date = None
  event_place = None
  if event := record.get("Event"):
    if event_date_dict := event.get("EventDate"):
      event_date = _parse_date(event_date_dict)
    if event_place_dict := event.get("EventPlace"):
      event_place = event_place_dict.get("Place")

  # Build person lookup by @pid
  persons_by_pid: dict[str, dict] = {}
  persons = record.get("Person", [])
  for person in persons:
    pid = person.get("@pid")
    if pid:
      persons_by_pid[pid] = person

  # Build role_map and collect facts from RelationEP
  role_map: dict[Role, str] = {}
  role_facts: list[RoleFact] = []

  relations = record.get("RelationEP", [])
  for relation in relations:
    person_ref = relation.get("PersonKeyRef")
    relation_type = relation.get("RelationType")
    if not person_ref or not relation_type:
      continue

    role = _lookup_role(relation_type)
    if not role:
      continue

    # For role_map, we use the @pid as the person_id
    role_map[role] = person_ref

    # Extract facts from the person
    person = persons_by_pid.get(person_ref)
    if person:
      role_facts.extend(_extract_person_facts(person, role))

  # Build urls
  urls = {"api": result.url}

  # Build metadata from Source
  metadata: dict = {}
  if source := record.get("Source"):
    if ref := source.get("SourceReference"):
      metadata["institution"] = ref.get("InstitutionName")
      metadata["archive"] = ref.get("Archive")
      metadata["collection"] = ref.get("Collection")
      metadata["registry_number"] = ref.get("RegistryNumber")
      metadata["document_number"] = ref.get("DocumentNumber")
    metadata["record_guid"] = source.get("RecordGUID")

  return SourceRecord(
    source_id=source_id,
    event_type=event_type,
    urls=urls,
    metadata=metadata,
    role_map=role_map,
    role_facts=role_facts,
    event_date=event_date,
    event_place=event_place,
  )
