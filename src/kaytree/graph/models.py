from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Literal

from frozendict import frozendict


class EventType(Enum):
  BIRTH = "birth"
  DEATH = "death"
  MARRIAGE = "marriage"
  PERSONAL = "personal"
  OTHER = "other"


class SourceOrigin(Enum):
  API = "api"
  MANUAL = "manual"


class Role(Enum):
  CHILD = "child"
  DECEASED = "deceased"

  FATHER = "father"
  MOTHER = "mother"

  HUSBAND = "husband"
  WIFE = "wife"

  HUSBAND_FATHER = "husband_father"
  HUSBAND_MOTHER = "husband_mother"
  WIFE_FATHER = "wife_father"
  WIFE_MOTHER = "wife_mother"


class Sex(Enum):
  MALE = "male"
  FEMALE = "female"


@dataclass(frozen=True)
class Date:
  year: int
  month: int | None = None
  day: int | None = None


@dataclass(frozen=True)
class Name:
  first: str
  last: str
  second: str | None = None
  prefix: str | None = None

  def __str__(self) -> str:
    parts = [self.first]
    if self.second:
      parts.append(self.second)
    if self.prefix:
      parts.append(self.prefix)
    parts.append(self.last)
    return " ".join(parts)


@dataclass(frozen=True)
class DatePlace:
  date: Date | None = None
  place: str | None = None


class RoleFactType(Enum):
  NAME = "name"
  SEX = "sex"
  AGE_YEARS = "age_years"
  PROFESSION = "profession"
  RESIDENCE = "residence"
  BIRTH = "birth"
  DEATH = "death"
  MARRIAGE = "marriage"


@dataclass(frozen=True)
class RoleFactBase:
  role: Role
  fact_type: RoleFactType


@dataclass(frozen=True)
class NameFact(RoleFactBase):
  value: Name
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
class ProfessionFact(RoleFactBase):
  value: str
  fact_type: Literal[RoleFactType.PROFESSION] = field(init=False, default=RoleFactType.PROFESSION)


@dataclass(frozen=True)
class ResidenceFact(RoleFactBase):
  value: str
  fact_type: Literal[RoleFactType.RESIDENCE] = field(init=False, default=RoleFactType.RESIDENCE)


@dataclass(frozen=True)
class BirthFact(RoleFactBase):
  value: DatePlace
  fact_type: Literal[RoleFactType.BIRTH] = field(init=False, default=RoleFactType.BIRTH)


@dataclass(frozen=True)
class DeathFact(RoleFactBase):
  value: DatePlace
  fact_type: Literal[RoleFactType.DEATH] = field(init=False, default=RoleFactType.DEATH)


@dataclass(frozen=True)
class MarriageFact(RoleFactBase):
  value: DatePlace
  fact_type: Literal[RoleFactType.MARRIAGE] = field(init=False, default=RoleFactType.MARRIAGE)


RoleFact = NameFact | SexFact | AgeYearsFact | ProfessionFact | ResidenceFact | BirthFact | DeathFact | MarriageFact


@dataclass(frozen=True)
class Witness:
  name: Name | None = None
  age_years: int | None = None
  profession: str | None = None
  residence: str | None = None


@dataclass(frozen=True)
class Source:
  source_id: str
  event_type: EventType
  urls: dict[str, str]
  metadata: dict[str, Any]
  role_map: dict[Role, str]
  role_facts: list[RoleFact]
  witnesses: list[Witness] = field(default_factory=list)
  event: DatePlace | None = None
  origin: SourceOrigin = SourceOrigin.API
  previous_spouse: Name | None = None  # From "weduwe/weduwnaar van X" in SourceRemark


@dataclass(frozen=True)
class Graph:
  sources: tuple[Source, ...]

  source_map: frozendict[str, tuple[Source, ...]]

  # Relationship maps
  father_map: frozendict[str, str]
  mother_map: frozendict[str, str]
  child_map: frozendict[str, str]
  spouse_map: frozendict[str, str]

  # Counter for generating sequential person IDs
  next_person_id: int = 1
