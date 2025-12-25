import json
from pathlib import Path
from typing import Any

from kaytree.graph.models import (
  AgeYearsFact,
  BirthDateFact,
  BirthPlaceFact,
  Date,
  DeathDateFact,
  DeathPlaceFact,
  EventType,
  MarriageDateFact,
  MarriagePlaceFact,
  NameFact,
  OccupationFact,
  Role,
  RoleFact,
  Sex,
  SexFact,
  SourceRecord,
)


def _date_to_dict(date: Date) -> dict[str, Any]:
  return {"year": date.year, "month": date.month, "day": date.day}


def _dict_to_date(d: dict[str, Any]) -> Date:
  return Date(year=d["year"], month=d.get("month"), day=d.get("day"))


def _fact_to_dict(fact: RoleFact) -> dict[str, Any]:
  base = {"type": fact.fact_type.value, "role": fact.role.value}
  if isinstance(fact, (NameFact, OccupationFact, BirthPlaceFact, DeathPlaceFact, MarriagePlaceFact)):
    base["value"] = fact.value
  elif isinstance(fact, SexFact):
    base["value"] = fact.value.value
  elif isinstance(fact, AgeYearsFact):
    base["value"] = fact.value
  elif isinstance(fact, (BirthDateFact, DeathDateFact, MarriageDateFact)):
    base["value"] = _date_to_dict(fact.value)
  return base


def _dict_to_fact(d: dict[str, Any]) -> RoleFact:
  role = Role(d["role"])
  fact_type = d["type"]
  value = d["value"]

  match fact_type:
    case "name":
      return NameFact(role=role, value=value)
    case "sex":
      return SexFact(role=role, value=Sex(value))
    case "age_years":
      return AgeYearsFact(role=role, value=value)
    case "occupation":
      return OccupationFact(role=role, value=value)
    case "birth_date":
      return BirthDateFact(role=role, value=_dict_to_date(value))
    case "birth_place":
      return BirthPlaceFact(role=role, value=value)
    case "death_date":
      return DeathDateFact(role=role, value=_dict_to_date(value))
    case "death_place":
      return DeathPlaceFact(role=role, value=value)
    case "marriage_date":
      return MarriageDateFact(role=role, value=_dict_to_date(value))
    case "marriage_place":
      return MarriagePlaceFact(role=role, value=value)
    case _:
      raise ValueError(f"Unknown fact type: {fact_type}")


def _source_to_dict(source: SourceRecord) -> dict[str, Any]:
  return {
    "source_id": source.source_id,
    "event_type": source.event_type.value,
    "urls": source.urls,
    "metadata": source.metadata,
    "event_date": _date_to_dict(source.event_date) if source.event_date else None,
    "event_place": source.event_place,
    "role_map": {role.value: person_id for role, person_id in source.role_map.items()},
    "role_facts": [_fact_to_dict(fact) for fact in source.role_facts],
  }


def _dict_to_source(d: dict[str, Any]) -> SourceRecord:
  return SourceRecord(
    source_id=d["source_id"],
    event_type=EventType(d["event_type"]),
    urls=d["urls"],
    metadata=d["metadata"],
    event_date=_dict_to_date(d["event_date"]) if d.get("event_date") else None,
    event_place=d.get("event_place"),
    role_map={Role(role): person_id for role, person_id in d["role_map"].items()},
    role_facts=[_dict_to_fact(fact) for fact in d["role_facts"]],
  )


def write(path: Path, sources: list[SourceRecord]) -> None:
  data = [_source_to_dict(source) for source in sources]
  path.write_text(json.dumps(data, indent=2))


def load(path: Path) -> list[SourceRecord]:
  data = json.loads(path.read_text())
  return [_dict_to_source(d) for d in data]
