from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Literal


class EventType(Enum):
  BIRTH = "birth"
  DEATH = "death"
  MARRIAGE = "marriage"
  PERSONAL = "personal"


class Role(Enum):
  CHILD = "child"
  DECEASED = "deceased"

  FATHER = "father"
  MOTHER = "mother"

  HUSBAND = "husband"
  WIFE = "wife"

  GROOM = "groom"
  BRIDE = "bride"

  GROOM_FATHER = "groom_father"
  GROOM_MOTHER = "groom_mother"
  BRIDE_FATHER = "bride_father"
  BRIDE_MOTHER = "bride_mother"


class Sex(Enum):
  MALE = "male"
  FEMALE = "female"


@dataclass(frozen=True)
class Date:
  year: int
  month: int | None = None
  day: int | None = None


class RoleFactType(Enum):
  NAME = "name"
  SEX = "sex"
  AGE_YEARS = "age_years"
  OCCUPATION = "occupation"

  BIRTH_DATE = "birth_date"
  BIRTH_PLACE = "birth_place"

  DEATH_DATE = "death_date"
  DEATH_PLACE = "death_place"

  MARRIAGE_DATE = "marriage_date"
  MARRIAGE_PLACE = "marriage_place"


@dataclass(frozen=True)
class RoleFactBase:
  role: Role
  fact_type: RoleFactType


@dataclass(frozen=True)
class NameFact(RoleFactBase):
  value: str
  fact_type: Literal[RoleFactType.NAME] = field(init=False, default=RoleFactType.NAME)


@dataclass(frozen=True)
class SexFact(RoleFactBase):
  value: Sex
  fact_type: Literal[RoleFactType.SEX] = field(init=False, default=RoleFactType.SEX)


@dataclass(frozen=True)
class AgeYearsFact(RoleFactBase):
  value: int
  fact_type: Literal[RoleFactType.AGE_YEARS] = field(init=False, default=RoleFactType.AGE_YEARS)


@dataclass(frozen=True)
class OccupationFact(RoleFactBase):
  value: str
  fact_type: Literal[RoleFactType.OCCUPATION] = field(init=False, default=RoleFactType.OCCUPATION)


@dataclass(frozen=True)
class BirthDateFact(RoleFactBase):
  value: Date
  fact_type: Literal[RoleFactType.BIRTH_DATE] = field(init=False, default=RoleFactType.BIRTH_DATE)


@dataclass(frozen=True)
class BirthPlaceFact(RoleFactBase):
  value: str
  fact_type: Literal[RoleFactType.BIRTH_PLACE] = field(init=False, default=RoleFactType.BIRTH_PLACE)


@dataclass(frozen=True)
class DeathDateFact(RoleFactBase):
  value: Date
  fact_type: Literal[RoleFactType.DEATH_DATE] = field(init=False, default=RoleFactType.DEATH_DATE)


@dataclass(frozen=True)
class DeathPlaceFact(RoleFactBase):
  value: str
  fact_type: Literal[RoleFactType.DEATH_PLACE] = field(init=False, default=RoleFactType.DEATH_PLACE)


@dataclass(frozen=True)
class MarriageDateFact(RoleFactBase):
  value: Date
  fact_type: Literal[RoleFactType.MARRIAGE_DATE] = field(init=False, default=RoleFactType.MARRIAGE_DATE)


@dataclass(frozen=True)
class MarriagePlaceFact(RoleFactBase):
  value: str
  fact_type: Literal[RoleFactType.MARRIAGE_PLACE] = field(init=False, default=RoleFactType.MARRIAGE_PLACE)


RoleFact = (
  NameFact
  | SexFact
  | AgeYearsFact
  | OccupationFact
  | BirthDateFact
  | BirthPlaceFact
  | DeathDateFact
  | DeathPlaceFact
  | MarriageDateFact
  | MarriagePlaceFact
)


@dataclass(frozen=True)
class SourceRecord:
  source_id: str
  event_type: EventType
  urls: dict[str, str]
  metadata: dict[str, Any]
  role_map: dict[Role, str]
  role_facts: list[RoleFact]
  event_date: Date | None = None
  event_place: str | None = None


@dataclass
class Graph:
  sources: list[SourceRecord]

  # Mappings for fast lookup
  _person_sources: dict[str, list[SourceRecord]]
  _person_parents: dict[str, tuple[str | None, str | None]]
  _person_children: dict[str, list[str]]
