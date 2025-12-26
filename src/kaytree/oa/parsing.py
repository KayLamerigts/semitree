import json

from kaytree.graph.models import (
  AgeYearsFact,
  BirthFact,
  Date,
  DatePlace,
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
from kaytree.oa import api as oa_api

KNOWN_RECORD_TYPES: dict[EventType, list[str]] = {
  EventType.BIRTH: ["bs geboorte"],
  EventType.DEATH: ["bs overlijden"],
  EventType.MARRIAGE: ["bs huwelijk"],
}

KNOWN_EVENTS: dict[EventType, list[str]] = {
  EventType.BIRTH: ["geboorte"],
  EventType.DEATH: ["overlijden"],
  EventType.MARRIAGE: ["huwelijk"],
}

# Relations used for API queries
KNOWN_QUERY_RELATIONS: dict[Role, list[str]] = {
  Role.CHILD: ["kind"],
  Role.DECEASED: ["overledene"],
  Role.HUSBAND: ["bruidegom"],
  Role.WIFE: ["bruid"],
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


def _lookup_event_type(value: str) -> EventType | None:
  normalized = value.lower()
  for event_type, values in KNOWN_RECORD_TYPES.items():
    if normalized in values:
      return event_type
  for event_type, values in KNOWN_EVENTS.items():
    if normalized in values:
      return event_type
  return None


def _lookup_role(value: str) -> Role | None:
  normalized = value.lower()
  for role, values in KNOWN_PARSE_RELATIONS.items():
    if normalized in values:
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


def _resolve_spouse_role(person_sex: Sex | None, other_sex: Sex | None = None) -> Role:
  """Determine spouse role based on gender. Uses person's own sex, or infers from partner's sex."""
  if person_sex == Sex.MALE:
    return Role.HUSBAND
  if person_sex == Sex.FEMALE:
    return Role.WIFE
  # Infer from other person's sex (e.g., if deceased is male, spouse is wife)
  if other_sex == Sex.MALE:
    return Role.WIFE
  if other_sex == Sex.FEMALE:
    return Role.HUSBAND
  # Default when gender unknown
  return Role.WIFE


def _parse_date(date_dict: dict) -> Date | None:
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
    years = age.get("PersonAgeYears") or age.get("PersonAgeLiteral")
    if years:
      facts.append(AgeYearsFact(role=role, value=int(years)))

  birth_date = _parse_date(person.get("BirthDate", {}))
  birth_place = person.get("BirthPlace", {}).get("Place")
  if birth_date or birth_place:
    facts.append(BirthFact(role=role, value=DatePlace(date=birth_date, place=birth_place)))

  if profession := person.get("Profession"):
    facts.append(ProfessionFact(role=role, value=profession))

  if residence := person.get("Residence", {}).get("Place"):
    facts.append(ResidenceFact(role=role, value=residence))

  return facts


def _extract_witness(person: dict) -> Witness:
  name = None
  if person_name := person.get("PersonName"):
    name = _parse_name(person_name)

  age_years = None
  if age := person.get("Age"):
    # Handle both PersonAgeYears and PersonAgeLiteral
    years = age.get("PersonAgeYears") or age.get("PersonAgeLiteral")
    if years:
      age_years = int(years)

  profession = person.get("Profession")
  residence = person.get("Residence", {}).get("Place")

  return Witness(name=name, age_years=age_years, profession=profession, residence=residence)


def to_source(archive: str, identifier: str, url: str, response: str) -> Source:
  """Convert an OpenArchieven API response to a Source."""
  record = json.loads(response)
  source_id = f"{archive}:{identifier}"

  # Determine event type from Source.SourceType or Event.EventType
  event_type = None
  if (source := record.get("Source")) and (record_type_str := source.get("SourceType")):
    event_type = _lookup_event_type(record_type_str)
  if not event_type and (event := record.get("Event")) and (event_type_str := event.get("EventType")):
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
  event_dateplace = DatePlace(date=event_date, place=event_place) if event_date or event_place else None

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
  witnesses: list[Witness] = []

  # First pass: find deceased person's sex for spouse role resolution
  deceased_sex: Sex | None = None
  relations = record.get("RelationEP", [])
  for relation in relations:
    if _lookup_role(relation.get("RelationType", "")) == Role.DECEASED:
      person_ref = relation.get("PersonKeyRef")
      if person_ref and (person := persons_by_pid.get(person_ref)):
        deceased_sex = _lookup_sex(person.get("Gender", ""))
      break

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
        person_sex = _lookup_sex(person.get("Gender", ""))
        role = _resolve_spouse_role(person_sex, deceased_sex)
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
            person_sex = _lookup_sex(person.get("Gender", ""))
            role = _resolve_spouse_role(person_sex, deceased_sex)
            role_map[role] = local_id
            role_facts.extend(_extract_person_facts(person, role))

  # Build urls
  urls = {
    "api": url,
    "openarchieven": oa_api.build_record_url(archive, identifier),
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
    if scans := source.get("SourceAvailableScans", {}).get("Scan"):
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

  if (event := record.get("Event")) and (event_remark := event.get("EventRemark")) and event_remark.get("Value"):
    metadata["event_remark"] = event_remark["Value"]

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
  )
