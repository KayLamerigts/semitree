import json
from pathlib import Path
from typing import Any

from kaytree.graph.models import (
  BirthDateFact,
  BirthPlaceFact,
  Date,
  DeathDateFact,
  DeathPlaceFact,
  EventType,
  MarriageDateFact,
  MarriagePlaceFact,
  NameFact,
  Role,
  RoleFact,
  Sex,
  SexFact,
  SourceRecord,
)


def _parse_date(date_str: str) -> Date:
  parts = date_str.split("-")
  return Date(
    year=int(parts[0]), month=int(parts[1]) if len(parts) > 1 else None, day=int(parts[2]) if len(parts) > 2 else None
  )


def _parse_sex(sex_str: str) -> Sex:
  return Sex.MALE if sex_str == "male" else Sex.FEMALE


def _convert_birth(data: dict[str, Any]) -> SourceRecord:
  facts = data["facts"]
  subjects = data["subjects"]
  child_id = subjects[0] if subjects else None

  role_map: dict[Role, str] = {}
  role_facts: list[RoleFact] = []

  if child_id:
    role_map[Role.CHILD] = child_id

  if "child_name" in facts:
    role_facts.append(NameFact(role=Role.CHILD, value=facts["child_name"]))
  if "child_sex" in facts:
    role_facts.append(SexFact(role=Role.CHILD, value=_parse_sex(facts["child_sex"])))
  if "birth_date" in facts:
    role_facts.append(BirthDateFact(role=Role.CHILD, value=_parse_date(facts["birth_date"])))
  if "birth_place" in facts:
    role_facts.append(BirthPlaceFact(role=Role.CHILD, value=facts["birth_place"]))

  if "father_name" in facts:
    role_facts.append(NameFact(role=Role.FATHER, value=facts["father_name"]))
  if "mother_name" in facts:
    role_facts.append(NameFact(role=Role.MOTHER, value=facts["mother_name"]))

  return SourceRecord(
    source_id=data["urls"].get("openarchieven", data["urls"].get("source", f"legacy-{data['number']}")),
    event_type=EventType.BIRTH,
    urls=data["urls"],
    metadata=data["metadata"],
    event_date=_parse_date(facts["birth_date"]) if "birth_date" in facts else None,
    event_place=facts.get("birth_place"),
    role_map=role_map,
    role_facts=role_facts,
  )


def _convert_death(data: dict[str, Any]) -> SourceRecord:
  facts = data["facts"]
  subjects = data["subjects"]
  deceased_id = subjects[0] if subjects else None

  role_map: dict[Role, str] = {}
  role_facts: list[RoleFact] = []

  if deceased_id:
    role_map[Role.DECEASED] = deceased_id

  if "deceased_name" in facts:
    role_facts.append(NameFact(role=Role.DECEASED, value=facts["deceased_name"]))
  if "death_date" in facts:
    role_facts.append(DeathDateFact(role=Role.DECEASED, value=_parse_date(facts["death_date"])))
  if "death_place" in facts:
    role_facts.append(DeathPlaceFact(role=Role.DECEASED, value=facts["death_place"]))

  if "father_name" in facts:
    role_facts.append(NameFact(role=Role.FATHER, value=facts["father_name"]))
  if "mother_name" in facts:
    role_facts.append(NameFact(role=Role.MOTHER, value=facts["mother_name"]))

  return SourceRecord(
    source_id=data["urls"].get("openarchieven", data["urls"].get("source", f"legacy-{data['number']}")),
    event_type=EventType.DEATH,
    urls=data["urls"],
    metadata=data["metadata"],
    event_date=_parse_date(facts["death_date"]) if "death_date" in facts else None,
    event_place=facts.get("death_place"),
    role_map=role_map,
    role_facts=role_facts,
  )


def _convert_marriage(data: dict[str, Any]) -> SourceRecord:
  facts = data["facts"]
  subjects = data["subjects"]

  role_map: dict[Role, str] = {}
  role_facts: list[RoleFact] = []

  if len(subjects) >= 1:
    role_map[Role.GROOM] = subjects[0]
  if len(subjects) >= 2:
    role_map[Role.BRIDE] = subjects[1]

  if "groom_name" in facts:
    role_facts.append(NameFact(role=Role.GROOM, value=facts["groom_name"]))
  if "bride_name" in facts:
    role_facts.append(NameFact(role=Role.BRIDE, value=facts["bride_name"]))
  if "marriage_date" in facts:
    role_facts.append(MarriageDateFact(role=Role.GROOM, value=_parse_date(facts["marriage_date"])))
    role_facts.append(MarriageDateFact(role=Role.BRIDE, value=_parse_date(facts["marriage_date"])))
  if "marriage_place" in facts:
    role_facts.append(MarriagePlaceFact(role=Role.GROOM, value=facts["marriage_place"]))
    role_facts.append(MarriagePlaceFact(role=Role.BRIDE, value=facts["marriage_place"]))

  if "groom_father_name" in facts:
    role_facts.append(NameFact(role=Role.GROOM_FATHER, value=facts["groom_father_name"]))
  if "groom_mother_name" in facts:
    role_facts.append(NameFact(role=Role.GROOM_MOTHER, value=facts["groom_mother_name"]))
  if "bride_father_name" in facts:
    role_facts.append(NameFact(role=Role.BRIDE_FATHER, value=facts["bride_father_name"]))
  if "bride_mother_name" in facts:
    role_facts.append(NameFact(role=Role.BRIDE_MOTHER, value=facts["bride_mother_name"]))

  return SourceRecord(
    source_id=data["urls"].get("openarchieven", data["urls"].get("source", f"legacy-{data['number']}")),
    event_type=EventType.MARRIAGE,
    urls=data["urls"],
    metadata=data["metadata"],
    event_date=_parse_date(facts["marriage_date"]) if "marriage_date" in facts else None,
    event_place=facts.get("marriage_place"),
    role_map=role_map,
    role_facts=role_facts,
  )


def convert(data: dict[str, Any]) -> SourceRecord:
  event_type = data["type"]
  match event_type:
    case "birth":
      return _convert_birth(data)
    case "death":
      return _convert_death(data)
    case "marriage":
      return _convert_marriage(data)
    case _:
      raise ValueError(f"Unknown event type: {event_type}")


def load(path: Path) -> list[SourceRecord]:
  data = json.loads(path.read_text())
  if isinstance(data, list):
    return [convert(item) for item in data]
  return [convert(data)]
