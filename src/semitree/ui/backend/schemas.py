"""Pydantic models for API request/response schemas."""

from pydantic import BaseModel


class RoleFactData(BaseModel):
  """A single fact about a role in a source."""

  role: str
  fact_type: str
  value: str  # Formatted string representation


class SourceInfo(BaseModel):
  """Info about a single source."""

  source_id: str
  event_type: str | None = None
  event_date: str | None = None
  event_place: str | None = None
  url: str | None = None
  role_facts: list[RoleFactData] = []
  metadata_json: str | None = None


class SourceStatus(BaseModel):
  """Status of a source slot with potentially multiple sources."""

  has_source: bool  # True if sources list is non-empty
  sources: list[SourceInfo] = []  # All sources for this slot
  # Legacy fields for backwards compat (first source)
  source_id: str | None = None
  event_type: str | None = None  # birth, death, marriage
  event_date: str | None = None
  event_place: str | None = None
  url: str | None = None
  role_facts: list[RoleFactData] = []
  metadata_json: str | None = None  # JSON string for display


class CoupleListItem(BaseModel):
  """A couple in the list view."""

  couple_id: str  # Format: father_id_mother_id
  father_name: str
  mother_name: str
  birth_father: SourceStatus
  birth_mother: SourceStatus
  marriage: SourceStatus
  death_father: SourceStatus
  death_mother: SourceStatus
  completion: int  # 0-5
  generation: int  # 0 = parents, 1 = grandparents, etc.
  position: int  # Order within generation (tree order)
  # Birth years from any source (BirthFact), not just birth sources
  birth_year_father: int | None = None
  birth_year_mother: int | None = None


class PersonContext(BaseModel):
  """Known facts about a person for search context."""

  names: list[str] = []
  birth_years: list[int] = []
  birth_places: list[str] = []
  death_years: list[int] = []
  death_places: list[str] = []
  marriage_years: list[int] = []
  marriage_places: list[str] = []
  places: list[str] = []


class SearchContext(BaseModel):
  """Full search context for a couple."""

  child: PersonContext | None = None
  husband: PersonContext | None = None
  wife: PersonContext | None = None
  husband_father: PersonContext | None = None
  husband_mother: PersonContext | None = None
  wife_father: PersonContext | None = None
  wife_mother: PersonContext | None = None


class YearRange(BaseModel):
  """An inferred year range."""

  start: int | None = None
  end: int | None = None


class InferredYears(BaseModel):
  """Inferred year ranges for all slots."""

  birth_husband: YearRange
  birth_wife: YearRange
  death_husband: YearRange
  death_wife: YearRange
  marriage: YearRange


class AdditionalSearchInfo(BaseModel):
  """Additional info to help with searching (name variants, etc.)."""

  husband_alternative_lastnames: list[str] = []
  wife_alternative_lastnames: list[str] = []


class CoupleDetail(BaseModel):
  """Detailed view of a couple with all sources."""

  couple_id: str
  father_id: str
  mother_id: str
  father_name: str
  mother_name: str
  birth_father: SourceStatus
  birth_mother: SourceStatus
  marriage: SourceStatus
  death_father: SourceStatus
  death_mother: SourceStatus
  # Single search context for the couple
  search_context: SearchContext | None = None
  # Inferred year ranges for each slot
  inferred_years: InferredYears | None = None
  # Additional search info (name variants)
  additional_search_info: AdditionalSearchInfo | None = None


class AddSourceRequest(BaseModel):
  """Request to add a source by URL."""

  url: str
  couple_id: str
  slot: str  # birth_father, birth_mother, marriage, death_father, death_mother


class AddSourceResponse(BaseModel):
  """Response after adding a source."""

  success: bool
  message: str
  source_id: str | None = None


class JobStatus(BaseModel):
  """Status of an async job."""

  job_id: str
  status: str  # pending, running, done, error
  result: dict | None = None
  error: str | None = None


class SearchJobRequest(BaseModel):
  """Request to start a search job."""

  couple_id: str
  slot: str  # birth_father, birth_mother, marriage, death_father, death_mother


class CandidateRoleFactResponse(BaseModel):
  """A single fact about a role in a candidate source."""

  role: str
  fact_type: str
  value: str


class CandidateResponse(BaseModel):
  """A candidate source record for display."""

  source_id: str
  url: str
  event_type: str
  event_date: str | None = None
  event_place: str | None = None
  role_facts: list[CandidateRoleFactResponse] = []
