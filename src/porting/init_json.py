import json
from pathlib import Path

from kaytree.graph.models import (
  Date,
  DatePlace,
  EventType,
  Name,
  NameFact,
  Role,
  Sex,
  SexFact,
  Source,
  SourceOrigin,
)
from kaytree.oa import api as oa_api
from kaytree.oa import parsing as oa_parsing


def _get_spouse_code(subject: str) -> str | None:
  """Get spouse's subject code. F↔M swap on last character."""
  if not subject or subject == "self":
    return None
  if subject[-1] == "F":
    return subject[:-1] + "M"
  elif subject[-1] == "M":
    return subject[:-1] + "F"
  return None


def _get_subject_sex(subject: str) -> Sex:
  """Get sex from subject code. F=male (Father), M=female (Mother)."""
  if not subject or subject == "self":
    raise ValueError(f"Cannot determine sex for subject: {subject}")
  if subject[-1] == "F":
    return Sex.MALE
  elif subject[-1] == "M":
    return Sex.FEMALE
  raise ValueError(f"Cannot determine sex for subject: {subject}")


def _get_parent_id(subject: str, parent: str, subject_to_id: dict[str, str]) -> str | None:
  """Get parent ID if the parent is a known subject, otherwise None (keep local ID)."""
  parent_codes = {
    "self": {"father": "F", "mother": "M"},
    "F": {"father": "FF", "mother": "FM"},
    "M": {"father": "MF", "mother": "MM"},
    "FF": {"father": "FFF", "mother": "FFM"},
    "FM": {"father": "FMF", "mother": "FMM"},
    "MF": {"father": "MFF", "mother": "MFM"},
    "MM": {"father": "MMF", "mother": "MMM"},
  }
  if subject not in parent_codes:
    return None
  parent_code = parent_codes[subject][parent]
  return subject_to_id.get(parent_code)


def _build_role_id_map(record_type: str, subjects: list[str], subject_to_id: dict[str, str]) -> dict[Role, str]:
  """Build a mapping from Role to person ID based on record type and subjects.

  Only maps roles for subjects that are in subject_to_id (known subjects).
  Parents are only mapped if they're known subjects; otherwise left as local IDs.
  """
  role_map: dict[Role, str] = {}

  if record_type == "birth" and len(subjects) >= 1:
    subject = subjects[0]
    if subject in subject_to_id:
      role_map[Role.CHILD] = subject_to_id[subject]
    if father_id := _get_parent_id(subject, "father", subject_to_id):
      role_map[Role.FATHER] = father_id
    if mother_id := _get_parent_id(subject, "mother", subject_to_id):
      role_map[Role.MOTHER] = mother_id

  elif record_type == "death" and len(subjects) >= 1:
    subject = subjects[0]
    if subject in subject_to_id:
      role_map[Role.DECEASED] = subject_to_id[subject]
    if father_id := _get_parent_id(subject, "father", subject_to_id):
      role_map[Role.FATHER] = father_id
    if mother_id := _get_parent_id(subject, "mother", subject_to_id):
      role_map[Role.MOTHER] = mother_id
    spouse_code = _get_spouse_code(subject)
    if spouse_code and spouse_code in subject_to_id:
      if subject[-1] == "F":
        role_map[Role.WIFE] = subject_to_id[spouse_code]
      else:
        role_map[Role.HUSBAND] = subject_to_id[spouse_code]

  elif record_type == "marriage" and len(subjects) >= 2:
    groom, bride = subjects[0], subjects[1]
    if groom in subject_to_id:
      role_map[Role.HUSBAND] = subject_to_id[groom]
    if bride in subject_to_id:
      role_map[Role.WIFE] = subject_to_id[bride]
    if father_id := _get_parent_id(groom, "father", subject_to_id):
      role_map[Role.HUSBAND_FATHER] = father_id
    if mother_id := _get_parent_id(groom, "mother", subject_to_id):
      role_map[Role.HUSBAND_MOTHER] = mother_id
    if father_id := _get_parent_id(bride, "father", subject_to_id):
      role_map[Role.WIFE_FATHER] = father_id
    if mother_id := _get_parent_id(bride, "mother", subject_to_id):
      role_map[Role.WIFE_MOTHER] = mother_id

  return role_map


def _remap_source_ids(source: Source, role_id_map: dict[Role, str]) -> Source:
  """Remap a source's role_map from local IDs to init IDs."""
  new_role_map: dict[Role, str] = {}
  for role, local_id in source.role_map.items():
    new_role_map[role] = role_id_map.get(role, local_id)

  return Source(
    source_id=source.source_id,
    event_type=source.event_type,
    urls=source.urls,
    metadata=source.metadata,
    role_map=new_role_map,
    role_facts=source.role_facts,
    witnesses=source.witnesses,
    event=source.event,
    origin=source.origin,
  )


def load(path: Path) -> list[Source]:
  """Load all init JSON files from a directory.

  For records with openarchieven URLs, fetches from the API to get complete data.
  For records without URLs (personal/manual), converts the init format directly.
  """
  # First pass: identify which subjects have API sources vs personal-only
  api_subjects: set[str] = set()
  personal_subjects: set[str] = set()
  files_data: list[tuple[Path, dict]] = []

  for file_path in sorted(path.glob("*.json")):
    with open(file_path) as f:
      data = json.load(f)
    files_data.append((file_path, data))

    urls = data.get("urls") or {}
    has_api = isinstance(urls, dict) and urls.get("openarchieven")
    subjects = data.get("subjects", [])
    if has_api:
      api_subjects.update(subjects)
    elif data.get("type") == "personal":
      personal_subjects.update(subjects)

  # Build subject-to-ID mapping: person:N for API subjects, init:X for personal-only
  subject_to_id: dict[str, str] = {}
  next_person_id = 1
  for subject in sorted(api_subjects):
    subject_to_id[subject] = f"person:{next_person_id}"
    next_person_id += 1
  for subject in sorted(personal_subjects):
    if subject not in subject_to_id:
      subject_to_id[subject] = f"init:{subject}"

  # Second pass: convert records
  sources: list[Source] = []
  source_counts: dict[tuple[str, str], int] = {}  # (person_id, event_type) -> count
  # Cache person IDs for parent roles, keyed by (subject, "father"/"mother")
  parent_id_cache: dict[tuple[str, str], str] = {}
  # Mutable counter for generating new person IDs (continues from subject IDs)
  person_id_counter = [next_person_id]

  for _file_path, data in files_data:
    urls = data.get("urls") or {}
    oa_url = urls.get("openarchieven") if isinstance(urls, dict) else None

    if oa_url:
      # Fetch from API for complete data, with ID remapping
      source = _fetch_from_api(oa_url, data, subject_to_id, source_counts, parent_id_cache, person_id_counter)
    else:
      # Convert init format for manual/personal records
      record_type = data["type"]
      if record_type == "personal":
        source = _convert_personal(data, subject_to_id)
      else:
        # Skip non-personal records without API URLs
        continue

    if source:
      sources.append(source)

  return sources


def _fetch_from_api(
  oa_url: str,
  init_data: dict,
  subject_to_id: dict[str, str],
  source_counts: dict[tuple[str, str], int],
  parent_id_cache: dict[tuple[str, str], str],
  person_id_counter: list[int],
) -> Source | None:
  """Fetch a record from the OpenArchieven API and remap IDs.

  Uses parent_id_cache to assign consistent person IDs to parents.
  Cache is keyed by (subject, "father"/"mother") to unify across event types.
  """
  try:
    archive, identifier = oa_api.parse_record_url(oa_url)
    url, record_data = oa_api.show(archive, identifier)

    if record_data is None:
      raise ValueError(f"Empty or invalid API response for {oa_url}")

    # Derive expected sex from subject code
    subjects = init_data.get("subjects", [])
    if not subjects:
      raise ValueError("No subjects in init data")
    expected_sex = _get_subject_sex(subjects[0])

    source = oa_parsing.to_source(archive, identifier, url, record_data, expected_sex)

    # Remap local IDs to known subject IDs
    record_type = init_data.get("type", "")
    subjects = init_data.get("subjects", [])
    if subjects:
      role_id_map = _build_role_id_map(record_type, subjects, subject_to_id)
      source = _remap_source_ids(source, role_id_map)

      # Convert remaining local IDs to person IDs for parent relationships
      source = _promote_parent_ids(source, subjects, parent_id_cache, person_id_counter)

      # Generate source_id in pipeline format: api:{person_id}:{event_type}:{count}
      subject = subjects[0]
      person_id = subject_to_id.get(subject)
      if person_id:
        event_type = source.event_type.value
        key = (person_id, event_type)
        count = source_counts.get(key, 0)
        source_counts[key] = count + 1
        new_source_id = f"api:{person_id}:{event_type}:{count}"
        source = Source(
          source_id=new_source_id,
          event_type=source.event_type,
          urls=source.urls,
          metadata=source.metadata,
          role_map=source.role_map,
          role_facts=source.role_facts,
          witnesses=source.witnesses,
          event=source.event,
          origin=source.origin,
        )

    return source
  except Exception as e:
    print(f"Error fetching {oa_url}: {e}")
    return None


# Map roles to normalized (subject_position, relationship) pairs
# subject_position: 0 = first subject (child/deceased/husband), 1 = second subject (wife)
ROLE_TO_RELATIVE: dict[Role, tuple[int, str]] = {
  Role.FATHER: (0, "father"),
  Role.MOTHER: (0, "mother"),
  Role.HUSBAND_FATHER: (0, "father"),
  Role.HUSBAND_MOTHER: (0, "mother"),
  Role.WIFE_FATHER: (1, "father"),
  Role.WIFE_MOTHER: (1, "mother"),
  # Spouse roles in death records
  Role.HUSBAND: (0, "spouse"),
  Role.WIFE: (0, "spouse"),
}


def _promote_parent_ids(
  source: Source,
  subjects: list[str],
  parent_id_cache: dict[tuple[str, str], str],
  person_id_counter: list[int],
) -> Source:
  """Convert local IDs to person IDs for relatives (parents and spouses).

  For the first source mentioning a relative, generates a new person:N ID.
  For subsequent sources, uses the cached person ID for consistency.
  """
  new_role_map: dict[Role, str] = {}

  for role, person_id in source.role_map.items():
    if person_id.startswith("local:") and role in ROLE_TO_RELATIVE:
      subject_pos, rel_type = ROLE_TO_RELATIVE[role]
      if subject_pos < len(subjects):
        subject = subjects[subject_pos]
        cache_key = (subject, rel_type)

        if cache_key in parent_id_cache:
          # Use the cached person ID
          new_role_map[role] = parent_id_cache[cache_key]
        else:
          # First source for this parent - generate new person ID
          new_id = f"person:{person_id_counter[0]}"
          person_id_counter[0] += 1
          parent_id_cache[cache_key] = new_id
          new_role_map[role] = new_id
      else:
        new_role_map[role] = person_id
    else:
      # Not a local ID or not a parent role, keep as-is
      new_role_map[role] = person_id

  if new_role_map == source.role_map:
    return source

  return Source(
    source_id=source.source_id,
    event_type=source.event_type,
    urls=source.urls,
    metadata=source.metadata,
    role_map=new_role_map,
    role_facts=source.role_facts,
    witnesses=source.witnesses,
    event=source.event,
    origin=source.origin,
  )


def _get_urls(data: dict) -> dict[str, str]:
  """Extract URLs, filtering out non-string values like scans list."""
  urls = data.get("urls") or {}
  if not isinstance(urls, dict):
    return {}
  return {k: v for k, v in urls.items() if isinstance(v, str)}


def _convert_personal(data: dict, subject_to_id: dict[str, str]) -> Source | None:
  """Convert personal type (contemporary person, no public records)."""
  subject = data["subjects"][0]
  facts = data["facts"]

  # Personal records use init:X IDs (no API source)
  person_id = subject_to_id.get(subject, f"init:{subject}")
  role_map: dict[Role, str] = {Role.CHILD: person_id}
  role_facts: list[NameFact | SexFact] = []

  # Child's name and sex
  name = oa_parsing.parse_name_string(facts.get("name", "")) or Name(first="", last="")
  role_facts.append(NameFact(role=Role.CHILD, value=name))

  if facts.get("sex") == "male":
    role_facts.append(SexFact(role=Role.CHILD, value=Sex.MALE))
  elif facts.get("sex") == "female":
    role_facts.append(SexFact(role=Role.CHILD, value=Sex.FEMALE))

  # Add parents if known (only if they're known subjects)
  if father_id := _get_parent_id(subject, "father", subject_to_id):
    role_map[Role.FATHER] = father_id
  if mother_id := _get_parent_id(subject, "mother", subject_to_id):
    role_map[Role.MOTHER] = mother_id

  # Birth event
  birth_event = None
  birth_date = _parse_date(facts.get("birth_date", ""))
  birth_place = facts.get("birth_place")
  if birth_date or birth_place:
    birth_event = DatePlace(date=birth_date, place=birth_place)

  return Source(
    source_id=f"init:{subject}:birth:{data['number']}",
    event_type=EventType.BIRTH,
    urls=_get_urls(data),
    metadata=data.get("metadata", {}),
    role_map=role_map,
    role_facts=role_facts,
    event=birth_event,
    origin=SourceOrigin.MANUAL,
  )


def _parse_date(date_str: str) -> Date | None:
  """Parse a date string like '1879-01-11' or '17 JUL 1957' or '1992'."""
  if not date_str:
    return None

  # Try ISO format first (YYYY-MM-DD)
  if "-" in date_str and len(date_str) == 10:
    parts = date_str.split("-")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
      return Date(year=int(parts[0]), month=int(parts[1]), day=int(parts[2]))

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

  parts = date_str.upper().split()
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
