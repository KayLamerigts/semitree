import json
from pathlib import Path

from kaytree.graph.models import (
  AgeYearsFact,
  Date,
  DatePlace,
  EventType,
  Name,
  NameFact,
  Role,
  Sex,
  SexFact,
  SourceRecord,
  SourceSource,
)
from kaytree.oa import api as oa_api
from kaytree.oa import parsing as oa_parsing

# Mapping from subject codes to person IDs and their parents
FAMILY_TREE = {
  "self": {"father": "F", "mother": "M"},
  "F": {"father": "FF", "mother": "FM"},
  "M": {"father": "MF", "mother": "MM"},
  "FF": {"father": "FFF", "mother": "FFM"},
  "FM": {"father": "FMF", "mother": "FMM"},
  "MF": {"father": "MFF", "mother": "MFM"},
  "MM": {"father": "MMF", "mother": "MMM"},
  "FFF": {"father": "FFFF", "mother": "FFFM"},
  "FFM": {"father": "FFMF", "mother": "FFMM"},
  "FMF": {"father": "FMFF", "mother": "FMFM"},
  "FMM": {"father": "FMMF", "mother": "FMMM"},
  "MFF": {"father": "MFFF", "mother": "MFFM"},
  "MFM": {"father": "MFMF", "mother": "MFMM"},
  "MMF": {"father": "MMFF", "mother": "MMFM"},
  "MMM": {"father": "MMMF", "mother": "MMMM"},
}


def load(path: Path) -> list[SourceRecord]:
  """Load all legacy JSON files from a directory.

  For records with openarchieven URLs, fetches from the API to get complete data.
  For records without URLs (personal/manual), converts the legacy format directly.
  """
  sources: list[SourceRecord] = []

  for file_path in sorted(path.glob("*.json")):
    with open(file_path) as f:
      data = json.load(f)

    # Check if this record has an openarchieven URL - if so, fetch from API
    urls = data.get("urls") or {}
    oa_url = urls.get("openarchieven") if isinstance(urls, dict) else None

    if oa_url:
      # Fetch from API for complete data
      source = _fetch_from_api(oa_url)
    else:
      # Convert legacy format for manual/personal records
      record_type = data["type"]
      if record_type == "personal":
        source = _convert_personal(data)
      else:
        # Skip non-personal records without API URLs
        continue

    if source:
      sources.append(source)

  return sources


def _fetch_from_api(oa_url: str) -> SourceRecord | None:
  """Fetch a record from the OpenArchieven API."""
  try:
    archive, identifier = oa_api.parse_record_url(oa_url)
    url, response = oa_api.show(archive, identifier)
    return oa_parsing.to_source(archive, identifier, url, response)
  except Exception as e:
    print(f"Error fetching {oa_url}: {e}")
    return None


def _get_source_source(data: dict) -> SourceSource:
  """Determine source_source based on whether record has openarchieven URL."""
  urls = data.get("urls") or {}
  if isinstance(urls, dict) and urls.get("openarchieven"):
    return SourceSource.API
  return SourceSource.MANUAL


def _get_urls(data: dict) -> dict[str, str]:
  """Extract URLs, filtering out non-string values like scans list."""
  urls = data.get("urls") or {}
  if not isinstance(urls, dict):
    return {}
  return {k: v for k, v in urls.items() if isinstance(v, str)}


def _convert_personal(data: dict) -> SourceRecord | None:
  """Convert personal type (contemporary person, no public records)."""
  subject = data["subjects"][0]
  facts = data["facts"]
  parents = FAMILY_TREE.get(subject, {})

  role_map: dict[Role, str] = {Role.CHILD: subject}
  role_facts: list[NameFact | SexFact] = []

  # Child's name and sex
  name = _parse_name(facts.get("name", ""))
  role_facts.append(NameFact(role=Role.CHILD, value=name))

  if facts.get("sex") == "male":
    role_facts.append(SexFact(role=Role.CHILD, value=Sex.MALE))
  elif facts.get("sex") == "female":
    role_facts.append(SexFact(role=Role.CHILD, value=Sex.FEMALE))

  # Add parents if known
  if "father" in parents:
    role_map[Role.FATHER] = parents["father"]
  if "mother" in parents:
    role_map[Role.MOTHER] = parents["mother"]

  # Birth event
  birth_event = None
  birth_date = _parse_date(facts.get("birth_date", ""))
  birth_place = facts.get("birth_place")
  if birth_date or birth_place:
    birth_event = DatePlace(date=birth_date, place=birth_place)

  return SourceRecord(
    source_id=f"legacy:{subject}:birth:{data['number']}",
    event_type=EventType.BIRTH,
    urls=_get_urls(data),
    metadata=data.get("metadata", {}),
    role_map=role_map,
    role_facts=role_facts,
    event=birth_event,
    source_source=SourceSource.MANUAL,
  )


def _convert_birth(data: dict) -> SourceRecord | None:
  """Convert birth record from archives."""
  subject = data["subjects"][0]
  facts = data["facts"]
  parents = FAMILY_TREE.get(subject, {})

  role_map: dict[Role, str] = {Role.CHILD: subject}
  role_facts: list[NameFact | SexFact] = []

  # Child
  if facts.get("child_name"):
    role_facts.append(NameFact(role=Role.CHILD, value=_parse_name(facts["child_name"])))
  if facts.get("child_sex") == "male":
    role_facts.append(SexFact(role=Role.CHILD, value=Sex.MALE))
  elif facts.get("child_sex") == "female":
    role_facts.append(SexFact(role=Role.CHILD, value=Sex.FEMALE))

  # Parents
  if "father" in parents:
    role_map[Role.FATHER] = parents["father"]
  if facts.get("father_name"):
    role_facts.append(NameFact(role=Role.FATHER, value=_parse_name(facts["father_name"])))

  if "mother" in parents:
    role_map[Role.MOTHER] = parents["mother"]
  if facts.get("mother_name"):
    role_facts.append(NameFact(role=Role.MOTHER, value=_parse_name(facts["mother_name"])))

  # Birth event
  birth_event = None
  birth_date = _parse_date(facts.get("birth_date", ""))
  birth_place = facts.get("birth_place")
  if birth_date or birth_place:
    birth_event = DatePlace(date=birth_date, place=birth_place)

  return SourceRecord(
    source_id=f"legacy:{subject}:birth:{data['number']}",
    event_type=EventType.BIRTH,
    urls=_get_urls(data),
    metadata=data.get("metadata", {}),
    role_map=role_map,
    role_facts=role_facts,
    event=birth_event,
    source_source=_get_source_source(data),
  )


def _convert_death(data: dict) -> SourceRecord | None:
  """Convert death record from archives."""
  subject = data["subjects"][0]
  facts = data["facts"]
  parents = FAMILY_TREE.get(subject, {})

  role_map: dict[Role, str] = {Role.DECEASED: subject}
  role_facts: list[NameFact | SexFact | AgeYearsFact] = []

  # Deceased
  if facts.get("deceased_name"):
    role_facts.append(NameFact(role=Role.DECEASED, value=_parse_name(facts["deceased_name"])))
  if facts.get("age_years"):
    role_facts.append(AgeYearsFact(role=Role.DECEASED, value=int(facts["age_years"])))

  # Parents
  if "father" in parents:
    role_map[Role.FATHER] = parents["father"]
  if facts.get("father_name"):
    role_facts.append(NameFact(role=Role.FATHER, value=_parse_name(facts["father_name"])))

  if "mother" in parents:
    role_map[Role.MOTHER] = parents["mother"]
  if facts.get("mother_name"):
    role_facts.append(NameFact(role=Role.MOTHER, value=_parse_name(facts["mother_name"])))

  # Death event
  death_event = None
  death_date = _parse_date(facts.get("death_date", ""))
  death_place = facts.get("death_place")
  if death_date or death_place:
    death_event = DatePlace(date=death_date, place=death_place)

  return SourceRecord(
    source_id=f"legacy:{subject}:death:{data['number']}",
    event_type=EventType.DEATH,
    urls=_get_urls(data),
    metadata=data.get("metadata", {}),
    role_map=role_map,
    role_facts=role_facts,
    event=death_event,
    source_source=_get_source_source(data),
  )


def _convert_marriage(data: dict) -> SourceRecord | None:
  """Convert marriage record from archives."""
  subjects = data["subjects"]
  groom_id = subjects[0]
  bride_id = subjects[1] if len(subjects) > 1 else None
  facts = data["facts"]

  groom_parents = FAMILY_TREE.get(groom_id, {})
  bride_parents = FAMILY_TREE.get(bride_id, {}) if bride_id else {}

  role_map: dict[Role, str] = {Role.HUSBAND: groom_id}
  if bride_id:
    role_map[Role.WIFE] = bride_id

  role_facts: list[NameFact | AgeYearsFact] = []

  # Groom
  if facts.get("groom_name"):
    role_facts.append(NameFact(role=Role.HUSBAND, value=_parse_name(facts["groom_name"])))
  if facts.get("groom_age"):
    role_facts.append(AgeYearsFact(role=Role.HUSBAND, value=int(facts["groom_age"])))

  # Bride
  if facts.get("bride_name"):
    role_facts.append(NameFact(role=Role.WIFE, value=_parse_name(facts["bride_name"])))
  if facts.get("bride_age"):
    role_facts.append(AgeYearsFact(role=Role.WIFE, value=int(facts["bride_age"])))

  # Groom's parents
  if "father" in groom_parents:
    role_map[Role.HUSBAND_FATHER] = groom_parents["father"]
  if facts.get("groom_father_name"):
    role_facts.append(NameFact(role=Role.HUSBAND_FATHER, value=_parse_name(facts["groom_father_name"])))

  if "mother" in groom_parents:
    role_map[Role.HUSBAND_MOTHER] = groom_parents["mother"]
  if facts.get("groom_mother_name"):
    role_facts.append(NameFact(role=Role.HUSBAND_MOTHER, value=_parse_name(facts["groom_mother_name"])))

  # Bride's parents
  if "father" in bride_parents:
    role_map[Role.WIFE_FATHER] = bride_parents["father"]
  if facts.get("bride_father_name"):
    role_facts.append(NameFact(role=Role.WIFE_FATHER, value=_parse_name(facts["bride_father_name"])))

  if "mother" in bride_parents:
    role_map[Role.WIFE_MOTHER] = bride_parents["mother"]
  if facts.get("bride_mother_name"):
    role_facts.append(NameFact(role=Role.WIFE_MOTHER, value=_parse_name(facts["bride_mother_name"])))

  # Marriage event
  marriage_event = None
  marriage_date = _parse_date(facts.get("marriage_date", ""))
  marriage_place = facts.get("marriage_place")
  if marriage_date or marriage_place:
    marriage_event = DatePlace(date=marriage_date, place=marriage_place)

  return SourceRecord(
    source_id=f"legacy:{groom_id}_{bride_id}:marriage:{data['number']}",
    event_type=EventType.MARRIAGE,
    urls=_get_urls(data),
    metadata=data.get("metadata", {}),
    role_map=role_map,
    role_facts=role_facts,
    event=marriage_event,
    source_source=_get_source_source(data),
  )


def _parse_name(name_str: str) -> Name:
  """Parse a name string into first/last components."""
  parts = name_str.strip().split()
  if not parts:
    return Name(first="", last="")
  if len(parts) == 1:
    return Name(first=parts[0], last="")

  # Check for prefixes like "De", "Van", etc.
  prefixes = {"de", "van", "den", "der", "het", "la", "le"}

  first = parts[0]
  rest = parts[1:]

  # Find where prefix starts (if any)
  prefix_start = None
  for i, part in enumerate(rest):
    if part.lower() in prefixes:
      prefix_start = i
      break

  if prefix_start is not None and prefix_start < len(rest) - 1:
    # Has prefix
    second = " ".join(rest[:prefix_start]) if prefix_start > 0 else None
    prefix = " ".join(rest[prefix_start:-1])
    last = rest[-1]
    return Name(first=first, second=second if second else None, prefix=prefix, last=last)
  else:
    # No prefix - last word is surname, middle words are second name
    last = rest[-1]
    second = " ".join(rest[:-1]) if len(rest) > 1 else None
    return Name(first=first, second=second, last=last)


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
