import re

from semitree.core.models import (
  AgeYearsFact,
  BirthFact,
  Date,
  DatePlace,
  DeathFact,
  EventType,
  Name,
  NameFact,
  ProfessionFact,
  ResidenceFact,
  Role,
  RoleFact,
  Sex,
  SexFact,
  Source,
  SourceOrigin,
  Witness,
)
from semitree.core import oa_client

# Note: API is case-sensitive for queries. Use exact casing as expected by API.
# API may return HTML entities like &shy; in sourcetype values - those fall through as None
# Record types with parent names (queryable - require parent name validation)
KNOWN_RECORD_TYPES: dict[EventType, list[str]] = {
  EventType.BIRTH: ["BS Geboorte", "DTB Dopen"],
  EventType.DEATH: ["BS Overlijden"],  # Only civil death certs have 99%+ parent names
  EventType.MARRIAGE: ["BS Huwelijk", "DTB Trouwen"],
  # Record types without parent names (interpretation-only)
  EventType.OTHER: [
    "Notariële archieven",
    "Bevolkingsregister",
    "rechterlijk register",
    "Rechterlijke archieven",
    # Moved from DEATH (0% have parent names):
    "Memories van Successie",
    "Bidprentjesverzameling",
    "Doodsbriefjes",
    "DTB Begraven",
    "Borgbrieven register",
    # Additional types discovered from API:
    "Allerhande acten",
    "Belastingen",
    "Commissieboeken",
    "DTB Lidmaten",
    "Dodenboek",
    "Doop, Trouw en Begraaf Registers",
    "Doop-, Trouw- en Begraafregisters (DTB)",
    "Inschrijvingsregister matrikels",
    "Kadaster 1832",
    "Leeuwarden Aanvulling Begraafboek",
    "Lidmatenregister",
    "Militairen",
    "Militairen 1795-1815",
    "Militieregister",
    "Militieregisters",
    "Ondertrouwregister",
    "Overlijdensinschrijving",
    "Passagiersregisters",
    "Patentregisters",
    "Poorterboeken",
    "Registratie onderscheidingen",
    "Rolboeken arr. rechtbanken",
    "Schepenprotocollen",
    "Verzoekschrift",
    "Vestbrieven",
    "doop-, trouw- en begraafregister",
    "gevangenisregisters",
    "militieregisters",
  ],
}

KNOWN_EVENTS: dict[EventType, list[str]] = {
  EventType.BIRTH: ["Geboorte", "Doop"],
  EventType.DEATH: ["Overlijden"],  # Only civil death events
  EventType.MARRIAGE: ["Huwelijk"],
  EventType.OTHER: [
    "Notariële akte",
    "Registratie",
    "akte",
    "Rechterlijke akte",
    # Moved from DEATH:
    "Memorie van successie",
    "Bidprentje",
    "Doodsbriefjes akten",
    "Begraven",
    "Borgbrief",
    # Additional event types discovered from API:
    "DTB Lidmaten inschrijving",
    "Handtekening",
    "Inschrijving",
    "Inschrijving Leeuwarden Aanvulling Begraafboek",
    "Inschrijving Universiteit Leuven",
    "Kadaster 1832 inschrijving",
    "Lidmatenregister registratie",
    "Lidmatenregistratie",
    "Militairen 1795-1815 inschrijving",
    "Militieregisters",
    "Militieregistersakte",
    "Notariële akten",
    "Onderscheiding",
    "Ondertrouw",
    "Rolboeken arr. rechtbanken inschrijving",
    "Schepenakte",
    "Successiememories",
    "allerhande acte",
    "commissieakte",
    "lidmaat",
    "lidmatenregistratie",
    "patentvermelding",
    "poorterakte",
    "registratie gevangenisregister",
    "registratie militieregister",
    "Vertrek",
    "vestbrief",
  ],
}

# Relations used for API queries (case-sensitive)
KNOWN_QUERY_RELATIONS: dict[Role, list[str]] = {
  Role.CHILD: ["Kind"],
  Role.DECEASED: ["Overledene"],
  Role.HUSBAND: ["Bruidegom"],
  Role.WIFE: ["Bruid"],
}

# Relations used for parsing/understanding source records (superset of query relations)
KNOWN_PARSE_RELATIONS: dict[Role, list[str]] = {
  Role.CHILD: ["kind"],
  Role.FATHER: ["vader"],
  Role.MOTHER: ["moeder"],
  Role.DECEASED: ["overledene"],
  Role.HUSBAND: ["bruidegom"],
  Role.WIFE: ["bruid"],
  Role.HUSBAND_FATHER: ["vader van de bruidegom"],
  Role.HUSBAND_MOTHER: ["moeder van de bruidegom"],
  Role.WIFE_FATHER: ["vader van de bruid"],
  Role.WIFE_MOTHER: ["moeder van de bruid"],
}

# Relation types that require gender-based resolution to HUSBAND or WIFE
KNOWN_SPOUSE_RELATIONS: list[str] = ["partner", "relatie"]

# Relation types that should be treated as witnesses
KNOWN_WITNESS_RELATIONS: list[str] = ["getuige"]

KNOWN_SEXES: dict[Sex, list[str]] = {
  Sex.MALE: ["man"],
  Sex.FEMALE: ["vrouw"],
}

# Dutch name prefixes (tussenvoegsel)
_NAME_PREFIXES = {"de", "van", "den", "der", "het", "la", "le", "ten", "ter", "te"}


def parse_name_string(name_str: str) -> Name | None:
  """Parse a name string like 'Petrus Smulders' or 'Maria van de Berg' into Name.

  Handles Dutch prefixes (tussenvoegsel): van, de, den, der, etc.
  Returns None if the name string is empty or has no recognizable parts.
  """
  parts = name_str.strip().split()
  if not parts:
    return None
  if len(parts) == 1:
    # Single word - treat as last name only
    return Name(first="", last=parts[0])

  first = parts[0]
  rest = parts[1:]

  # Find where prefix starts (if any)
  prefix_start = None
  for i, part in enumerate(rest):
    if part.lower() in _NAME_PREFIXES:
      prefix_start = i
      break

  if prefix_start is not None and prefix_start < len(rest) - 1:
    # Has prefix: e.g., "Maria van de Berg" -> first=Maria, prefix="van de", last=Berg
    second = " ".join(rest[:prefix_start]) if prefix_start > 0 else None
    prefix = " ".join(rest[prefix_start:-1])
    last = rest[-1]
    return Name(first=first, second=second if second else None, prefix=prefix, last=last)
  else:
    # No prefix: last word is surname, middle words are second name
    last = rest[-1]
    second = " ".join(rest[:-1]) if len(rest) > 1 else None
    return Name(first=first, second=second, last=last)


def _extract_previous_spouse(source_remark: list[dict] | dict | None) -> Name | None:
  """Extract previous spouse name from 'weduwe van X' or 'weduwnaar van X' patterns.

  Examples:
    - "Eerder weduwe van Petrus Smulders." -> Name(first="Petrus", last="Smulders")
    - "weduwnaar van Maria de Jong" -> Name(first="Maria", last="Jong", prefix="de")
  """
  if not source_remark:
    return None
  if isinstance(source_remark, dict):
    source_remark = [source_remark]

  for remark in source_remark:
    value = remark.get("Value", "")
    # Value can be empty list/dict from API - skip if not a string
    if not isinstance(value, str):
      continue
    # Match "weduwe van X" (widow) or "weduwnaar van X" (widower)
    # Case insensitive, captures name until period, comma, or end
    match = re.search(r"wedu(?:we|wnaar) van ([^.,]+)", value, re.IGNORECASE)
    if match:
      name_str = match.group(1).strip()
      return parse_name_string(name_str)

  return None


def _lookup_event_type(value: str) -> EventType | None:
  normalized = value.lower()
  # Strip "other:" prefix if present (API sometimes prefixes types this way)
  if normalized.startswith("other:"):
    normalized = normalized[6:]
  for event_type, values in KNOWN_RECORD_TYPES.items():
    if normalized in [v.lower() for v in values]:
      return event_type
  for event_type, values in KNOWN_EVENTS.items():
    if normalized in [v.lower() for v in values]:
      return event_type
  return None


def _lookup_role(value: str) -> Role | None:
  normalized = value.lower()
  for role, values in KNOWN_PARSE_RELATIONS.items():
    if normalized in [v.lower() for v in values]:
      return role
  return None


def _lookup_sex(value: str) -> Sex | None:
  normalized = value.lower()
  for sex, values in KNOWN_SEXES.items():
    if normalized in values:
      return sex
  return None


def _is_witness_relation(relation_type: str) -> bool:
  return relation_type.lower() in KNOWN_WITNESS_RELATIONS


def _is_spouse_relation(relation_type: str) -> bool:
  return relation_type.lower() in KNOWN_SPOUSE_RELATIONS


def _parse_date(date_dict: dict) -> Date | None:
  if not date_dict:
    return None
  year = date_dict.get("Year")
  if not year:
    return None
  # Validate year is numeric (API sometimes returns place names in Year field)
  year_str = str(year)
  if not year_str.isdigit():
    return None
  return Date(
    year=int(year_str),
    month=int(date_dict["Month"]) if date_dict.get("Month") else None,
    day=int(date_dict["Day"]) if date_dict.get("Day") else None,
  )


def _parse_name(person_name: dict) -> Name | None:
  first_names = person_name.get("PersonNameFirstName", "")
  last = person_name.get("PersonNameLastName")
  prefix = person_name.get("PersonNamePrefixLastName")

  if not last:
    return None

  # Split first names: first word is first name, rest are second names
  parts = first_names.split() if first_names else []
  first = parts[0] if parts else ""
  second = " ".join(parts[1:]) if len(parts) > 1 else None

  if not first:
    return None

  return Name(first=first, last=last, second=second, prefix=prefix)


def _parse_age(value: str) -> int | None:
  """Parse age from string like '77' or '77 Jaar'. Returns None if invalid or out of range."""
  match = re.search(r"\d+", value)
  if not match:
    return None
  age = int(match.group())
  if 0 <= age <= 100:
    return age
  return None


def _parse_remark_date(value: str) -> Date | None:
  """Parse date from PersonRemark format like '03-03-1881' (DD-MM-YYYY)."""
  parts = value.split("-")
  if len(parts) == 3 and all(p.isdigit() for p in parts):
    day, month, year = int(parts[0]), int(parts[1]), int(parts[2])
    return Date(year=year, month=month, day=day)
  return None


def _extract_person_facts(person: dict, role: Role) -> list[RoleFact]:
  facts: list[RoleFact] = []

  if person_name := person.get("PersonName"):
    name = _parse_name(person_name)
    if name:
      facts.append(NameFact(role=role, value=name))

  if gender := person.get("Gender"):
    sex = _lookup_sex(gender)
    if sex:
      facts.append(SexFact(role=role, value=sex))

  if age := person.get("Age"):
    # Handle both PersonAgeYears and PersonAgeLiteral
    years_str = age.get("PersonAgeYears") or age.get("PersonAgeLiteral")
    if years_str and (years := _parse_age(str(years_str))):
      facts.append(AgeYearsFact(role=role, value=years))

  birth_date = _parse_date(person.get("BirthDate", {}))
  birth_place = person.get("BirthPlace", {}).get("Place")
  if birth_date or birth_place:
    facts.append(BirthFact(role=role, value=DatePlace(date=birth_date, place=birth_place)))

  if profession := person.get("Profession"):
    facts.append(ProfessionFact(role=role, value=profession))

  if residence := person.get("Residence", {}).get("Place"):
    facts.append(ResidenceFact(role=role, value=residence))

  # Extract death info from PersonRemark (common in Memorie van successie)
  if person_remarks := person.get("PersonRemark"):
    if isinstance(person_remarks, dict):
      person_remarks = [person_remarks]
    death_date = None
    death_place = None
    for remark in person_remarks:
      key = remark.get("@Key", "").lower()
      value = remark.get("Value", "")
      if key == "deat_date" and value:
        death_date = _parse_remark_date(value)
      elif key == "deat_plac" and value:
        death_place = value
    if death_date or death_place:
      facts.append(DeathFact(role=role, value=DatePlace(date=death_date, place=death_place)))

  return facts


def _extract_witness(person: dict) -> Witness:
  name = None
  if person_name := person.get("PersonName"):
    name = _parse_name(person_name)

  age_years = None
  if age := person.get("Age"):
    # Handle both PersonAgeYears and PersonAgeLiteral
    years_str = age.get("PersonAgeYears") or age.get("PersonAgeLiteral")
    if years_str:
      age_years = _parse_age(str(years_str))

  profession = person.get("Profession")
  residence = person.get("Residence", {}).get("Place")

  return Witness(name=name, age_years=age_years, profession=profession, residence=residence)


def to_source(archive: str, identifier: str, url: str, record: dict, expected_sex: Sex) -> Source | None:
  """Convert a parsed OpenArchieven API response to a Source.

  Args:
    record: Parsed JSON response from the API.
    expected_sex: The sex of the target person (from prior records).
      Used to assign spouse roles correctly and to validate against API data.
  """
  source_id = f"{archive}:{identifier}"

  # Normalize Event to a single dict (API may return list of events)
  event_raw = record.get("Event")
  event: dict | None = None
  if isinstance(event_raw, list) and event_raw:
    event = event_raw[0]  # Take the first event
  elif isinstance(event_raw, dict):
    event = event_raw

  # Determine event type from Source.SourceType or Event.EventType
  event_type = None
  if (source := record.get("Source")) and (record_type_str := source.get("SourceType")):
    event_type = _lookup_event_type(record_type_str)
  if not event_type and event and (event_type_str := event.get("EventType")):
    event_type = _lookup_event_type(event_type_str)
  if not event_type:
    return None

  # Extract event date and place
  event_date = None
  event_place = None
  if event:
    if event_date_dict := event.get("EventDate"):
      event_date = _parse_date(event_date_dict)
    if event_place_dict := event.get("EventPlace"):
      event_place = event_place_dict.get("Place")
  event_dateplace = DatePlace(date=event_date, place=event_place) if event_date or event_place else None

  # Build person lookup by @pid
  persons_by_pid: dict[str, dict] = {}
  persons = record.get("Person", [])
  if isinstance(persons, dict):
    persons = [persons]
  for person in persons:
    pid = person.get("@pid")
    if pid:
      persons_by_pid[pid] = person

  # Build role_map and collect facts from RelationEP
  role_map: dict[Role, str] = {}
  role_facts: list[RoleFact] = []
  witnesses: list[Witness] = []

  relations = record.get("RelationEP", [])
  if isinstance(relations, dict):
    relations = [relations]

  for relation in relations:
    person_ref = relation.get("PersonKeyRef")
    relation_type = relation.get("RelationType", "")
    if not person_ref or not relation_type:
      continue

    person = persons_by_pid.get(person_ref)

    # Handle witnesses
    if _is_witness_relation(relation_type):
      if person:
        witnesses.append(_extract_witness(person))
      continue

    # Handle spouse relations (partner)
    if _is_spouse_relation(relation_type):
      if person:
        # Spouse role is opposite of target's sex
        role = Role.WIFE if expected_sex == Sex.MALE else Role.HUSBAND
        role_map[role] = f"local:{source_id}:{person_ref}"
        role_facts.extend(_extract_person_facts(person, role))
      continue

    # Handle standard relations
    role = _lookup_role(relation_type)
    if not role:
      continue

    role_map[role] = f"local:{source_id}:{person_ref}"
    if person:
      role_facts.extend(_extract_person_facts(person, role))

  # Handle RelationPP (person-to-person relationships like spouse in death records)
  relation_pp = record.get("RelationPP")
  if relation_pp:
    if isinstance(relation_pp, dict):
      relation_pp = [relation_pp]
    for rel in relation_pp:
      rel_type = rel.get("RelationType", "")
      if not _is_spouse_relation(rel_type):
        continue
      person_refs = rel.get("PersonKeyRef", [])
      if isinstance(person_refs, str):
        person_refs = [person_refs]
      # Find persons not already in role_map (the spouse)
      for pref in person_refs:
        local_id = f"local:{source_id}:{pref}"
        if local_id not in role_map.values():
          person = persons_by_pid.get(pref)
          if person:
            # Spouse role is opposite of target's sex
            role = Role.WIFE if expected_sex == Sex.MALE else Role.HUSBAND
            role_map[role] = local_id
            role_facts.extend(_extract_person_facts(person, role))

  # Build urls
  urls = {
    "api": url,
    "openarchieven": oa_client.build_record_url(archive, identifier),
  }

  # Build metadata from Source and Event
  metadata: dict = {}
  if source := record.get("Source"):
    if ref := source.get("SourceReference"):
      if ref.get("InstitutionName"):
        metadata["institution"] = ref["InstitutionName"]
      if ref.get("Archive"):
        metadata["archive"] = ref["Archive"]
      if ref.get("Collection"):
        metadata["collection"] = ref["Collection"]
      if ref.get("RegistryNumber"):
        metadata["registry_number"] = ref["RegistryNumber"]
      if ref.get("DocumentNumber"):
        metadata["document_number"] = ref["DocumentNumber"]
      if ref.get("Place"):
        metadata["place"] = ref["Place"]
      if ref.get("Book"):
        metadata["book"] = ref["Book"]
    if source.get("RecordGUID"):
      metadata["record_guid"] = source["RecordGUID"]
    if source.get("SourceType"):
      metadata["record_type"] = source["SourceType"]
    if (source_date := source.get("SourceDate")) and (parsed := _parse_date(source_date)):
      metadata["source_date"] = f"{parsed.year}-{parsed.month or 1:02d}-{parsed.day or 1:02d}"
    if source.get("SourceLastChangeDate"):
      metadata["source_last_change_date"] = source["SourceLastChangeDate"]
    if source_place := source.get("SourcePlace", {}).get("Place"):
      metadata["source_place"] = source_place
    if source_index := source.get("SourceIndexDate"):
      if source_index.get("From"):
        metadata["source_index_from"] = source_index["From"]
      if source_index.get("To"):
        metadata["source_index_to"] = source_index["To"]
    if source.get("SourceDigitalOriginal"):
      metadata["source_digital_original"] = source["SourceDigitalOriginal"]
    if source_remark := source.get("SourceRemark"):
      # SourceRemark can be a dict or a list of dicts
      if isinstance(source_remark, list):
        metadata["source_remarks"] = source_remark
      elif isinstance(source_remark, dict):
        if source_remark.get("@Key"):
          metadata["source_remark_key"] = source_remark["@Key"]
        if source_remark.get("Value"):
          metadata["source_remark_value"] = source_remark["Value"]
    source_available_scans = source.get("SourceAvailableScans", {})
    if isinstance(source_available_scans, dict) and (scans := source_available_scans.get("Scan")):
      if isinstance(scans, dict):
        scans = [scans]
      scan_list = []
      for s in scans:
        scan_data: dict = {}
        if uri := s.get("Uri"):
          scan_data["uri"] = uri
        if uri_preview := s.get("UriPreview"):
          scan_data["uri_preview"] = uri_preview
        if uri_viewer := s.get("UriViewer"):
          scan_data["uri_viewer"] = uri_viewer
        if order := s.get("OrderSequenceNumber"):
          scan_data["order"] = int(order)
        if scan_data:
          scan_list.append(scan_data)
      if scan_list:
        metadata["scans"] = scan_list

  if event and (event_remark := event.get("EventRemark")):
    if isinstance(event_remark, list):
      remarks = [r.get("Value") for r in event_remark if r.get("Value")]
      if remarks:
        metadata["event_remark"] = "; ".join(remarks)
    elif event_remark.get("Value"):
      metadata["event_remark"] = event_remark["Value"]

  # Extract previous spouse from SourceRemark (e.g., "weduwe van Petrus Smulders")
  previous_spouse = _extract_previous_spouse(record.get("Source", {}).get("SourceRemark"))

  # Also check PersonRemark on the deceased person (some records have it there instead)
  if not previous_spouse and Role.DECEASED in role_map:
    deceased_local_id = role_map[Role.DECEASED]
    # Extract person_ref from "local:{archive}:{identifier}:{person_ref}"
    # Format: local:archive:identifier:person_ref (person_ref may contain colons)
    parts = deceased_local_id.split(":")
    if len(parts) >= 4:
      deceased_pid = ":".join(parts[3:])  # Skip local, archive, identifier
      if deceased_person := persons_by_pid.get(deceased_pid):
        person_remark = deceased_person.get("PersonRemark")
        previous_spouse = _extract_previous_spouse(person_remark)

  return Source(
    source_id=source_id,
    event_type=event_type,
    urls=urls,
    metadata=metadata,
    role_map=role_map,
    role_facts=role_facts,
    witnesses=witnesses,
    event=event_dateplace,
    origin=SourceOrigin.API,
    previous_spouse=previous_spouse,
  )
