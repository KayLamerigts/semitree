"""Year range inference for searching historical records.

This module infers reasonable year bounds for API queries based on known facts
about a person and their family relationships.

## Systematic Methodology

1. Enumerate all people in context: Target, Father, Mother, Spouse, Child,
   Spouse_father, Spouse_mother

2. Enumerate all facts per person: birth_year, death_year, marriage_year,
   datestamped_age

3. For each (target_event, source_person, source_fact), derive constraint:
   "If I know X about person P, what does that tell me about target's event E?"

4. Express as: [lower_bound_formula, upper_bound_formula]

5. Code follows matrix: each row = one constraint added to bounds lists
"""

from collections.abc import Callable
from typing import TYPE_CHECKING

from kaytree.graph import models as graph_models

if TYPE_CHECKING:
  from kaytree.engine.searching import PersonSearchContext, SearchContext

# =============================================================================
# BASE ASSUMPTIONS
# =============================================================================
# These biological/genealogical constraints bound all inferences.

MIN_PARENT_AGE = 15  # Earliest age a person can have children
MAX_PARENT_AGE = 50  # Latest age a person can have children
MIN_MARRIAGE_AGE = 15  # Earliest age to marry
MAX_MARRIAGE_AGE = 60  # Latest age to marry
MAX_LIFESPAN = 100  # Maximum age a person can live
YEAR_MARGIN = 1  # Margin for date imprecision in records

# =============================================================================
# INFERENCE RULE TYPES
# =============================================================================
# Each inference rule is a tuple:
#   (person_key, fact_key, lower_fn, upper_fn)
#
# - person_key: which person in SearchContext ('target', 'father', 'mother',
#   'spouse', 'child', 'spouse_father', 'spouse_mother')
# - fact_key: which fact type ('birth', 'death', 'marriage')
# - lower_fn: function(min_year, max_year) -> int | None for lower bound
# - upper_fn: function(min_year, max_year) -> int | None for upper bound
#
# The functions receive (min_year, max_year) from the fact's years list.
# Return None to indicate no constraint from this source.

InferenceFn = Callable[[int, int], int | None]
InferenceRule = tuple[str, str, InferenceFn | None, InferenceFn | None]


# =============================================================================
# BIRTH YEAR INFERENCE RULES
# =============================================================================
# Inferring target's birth year from various sources.

BIRTH_INFERENCE_RULES: list[InferenceRule] = [
  # From target's own birth: direct constraint with margin
  ("target", "birth", lambda lo, hi: lo - YEAR_MARGIN, lambda lo, hi: hi + YEAR_MARGIN),
  # From target's own marriage: target married at MIN_MARRIAGE_AGE to MAX_MARRIAGE_AGE
  ("target", "marriage", lambda lo, hi: lo - MAX_MARRIAGE_AGE, lambda lo, hi: hi - MIN_MARRIAGE_AGE),
  # From father's birth: target born when father was MIN_PARENT_AGE to MAX_PARENT_AGE
  ("father", "birth", lambda lo, hi: lo + MIN_PARENT_AGE, lambda lo, hi: hi + MAX_PARENT_AGE),
  # From father's death: target born before father died (+ margin for posthumous)
  ("father", "death", None, lambda lo, hi: hi + YEAR_MARGIN),
  # From mother's birth: target born when mother was MIN_PARENT_AGE to MAX_PARENT_AGE
  ("mother", "birth", lambda lo, hi: lo + MIN_PARENT_AGE, lambda lo, hi: hi + MAX_PARENT_AGE),
  # From mother's death: target born before mother died (+ margin for posthumous)
  ("mother", "death", None, lambda lo, hi: hi + YEAR_MARGIN),
  # From child's birth: target was MIN_PARENT_AGE to MAX_PARENT_AGE when child born
  ("child", "birth", lambda lo, hi: lo - MAX_PARENT_AGE, lambda lo, hi: hi - MIN_PARENT_AGE),
  # From child's death: target must have existed before child dies
  # Child could live MAX_LIFESPAN, so child born at death - MAX_LIFESPAN
  # Target born at (death - MAX_LIFESPAN) - MAX_PARENT_AGE to death - MIN_PARENT_AGE
  (
    "child",
    "death",
    lambda lo, hi: lo - MAX_LIFESPAN - MAX_PARENT_AGE,
    lambda lo, hi: hi - MIN_PARENT_AGE,
  ),
  # From spouse's birth: marriage constrains birth
  # Spouse married at MIN_MARRIAGE_AGE to MAX_MARRIAGE_AGE
  # Target married at MIN_MARRIAGE_AGE to MAX_MARRIAGE_AGE
  # So target born: (spouse_birth + MIN_MARRIAGE_AGE) - MAX_MARRIAGE_AGE to
  #                 (spouse_birth + MAX_MARRIAGE_AGE) - MIN_MARRIAGE_AGE
  (
    "spouse",
    "birth",
    lambda lo, hi: lo + MIN_MARRIAGE_AGE - MAX_MARRIAGE_AGE,
    lambda lo, hi: hi + MAX_MARRIAGE_AGE - MIN_MARRIAGE_AGE,
  ),
  # From spouse's death: target married before spouse died
  # Target married at MIN_MARRIAGE_AGE, so target born <= spouse_death - MIN_MARRIAGE_AGE
  ("spouse", "death", None, lambda lo, hi: hi - MIN_MARRIAGE_AGE),
  # From spouse's marriage: target married at MIN_MARRIAGE_AGE to MAX_MARRIAGE_AGE
  ("spouse", "marriage", lambda lo, hi: lo - MAX_MARRIAGE_AGE, lambda lo, hi: hi - MIN_MARRIAGE_AGE),
]

# =============================================================================
# DEATH YEAR INFERENCE RULES
# =============================================================================
# Inferring target's death year from various sources.

DEATH_INFERENCE_RULES: list[InferenceRule] = [
  # From target's own death: direct constraint with margin
  ("target", "death", lambda lo, hi: lo - YEAR_MARGIN, lambda lo, hi: hi + YEAR_MARGIN),
  # From target's birth: death between birth + MIN_PARENT_AGE and birth + MAX_LIFESPAN
  # MIN_PARENT_AGE because we're searching for ancestors who had children
  ("target", "birth", lambda lo, hi: lo + MIN_PARENT_AGE, lambda lo, hi: hi + MAX_LIFESPAN),
  # From target's marriage: target was alive at marriage
  # Married at MIN_MARRIAGE_AGE to MAX_MARRIAGE_AGE
  # Dies at marriage to marriage + (MAX_LIFESPAN - MIN_MARRIAGE_AGE)
  ("target", "marriage", lambda lo, hi: lo, lambda lo, hi: hi + MAX_LIFESPAN - MIN_MARRIAGE_AGE),
  # From child's birth: target alive at child's birth, dies within remaining lifespan
  ("child", "birth", lambda lo, hi: lo - YEAR_MARGIN, lambda lo, hi: hi + MAX_LIFESPAN - MIN_PARENT_AGE),
  # From child's death: target alive at child's birth
  ("child", "death", lambda lo, hi: lo - YEAR_MARGIN, lambda lo, hi: hi + MAX_LIFESPAN - MIN_PARENT_AGE),
  # From spouse's birth: target alive at marriage (spouse was at least MIN_MARRIAGE_AGE)
  ("spouse", "birth", lambda lo, hi: lo + MIN_MARRIAGE_AGE, None),
  # From father's birth: target born at father_birth + MIN_PARENT_AGE to MAX_PARENT_AGE
  # Target dies at birth + MIN_PARENT_AGE to birth + MAX_LIFESPAN
  (
    "father",
    "birth",
    lambda lo, hi: lo + MIN_PARENT_AGE + MIN_PARENT_AGE,
    lambda lo, hi: hi + MAX_PARENT_AGE + MAX_LIFESPAN,
  ),
  # From father's death: target born <= father_death + margin
  # Target dies at birth + MAX_LIFESPAN <= father_death + margin + MAX_LIFESPAN
  ("father", "death", None, lambda lo, hi: hi + YEAR_MARGIN + MAX_LIFESPAN),
  # From mother's birth: same logic as father
  (
    "mother",
    "birth",
    lambda lo, hi: lo + MIN_PARENT_AGE + MIN_PARENT_AGE,
    lambda lo, hi: hi + MAX_PARENT_AGE + MAX_LIFESPAN,
  ),
  # From mother's death: same logic as father
  ("mother", "death", None, lambda lo, hi: hi + YEAR_MARGIN + MAX_LIFESPAN),
]

# =============================================================================
# MARRIAGE YEAR INFERENCE RULES
# =============================================================================
# Inferring target's marriage year from various sources.

MARRIAGE_INFERENCE_RULES: list[InferenceRule] = [
  # From target's birth: married at MIN_MARRIAGE_AGE to MAX_MARRIAGE_AGE
  ("target", "birth", lambda lo, hi: lo + MIN_MARRIAGE_AGE, lambda lo, hi: hi + MAX_MARRIAGE_AGE),
  # From target's death: marriage before death
  ("target", "death", None, lambda lo, hi: hi),
  # From spouse's birth: spouse married at MIN_MARRIAGE_AGE to MAX_MARRIAGE_AGE
  ("spouse", "birth", lambda lo, hi: lo + MIN_MARRIAGE_AGE, lambda lo, hi: hi + MAX_MARRIAGE_AGE),
  # From spouse's death: marriage before spouse's death
  ("spouse", "death", None, lambda lo, hi: hi),
  # From child's birth: marriage before child born, parent was at least MIN_MARRIAGE_AGE
  # Parent was at most MAX_PARENT_AGE at child's birth, so born >= child_birth - MAX_PARENT_AGE
  # Married at MIN_MARRIAGE_AGE, so marriage >= (child_birth - MAX_PARENT_AGE) + MIN_MARRIAGE_AGE
  (
    "child",
    "birth",
    lambda lo, hi: lo - MAX_PARENT_AGE + MIN_MARRIAGE_AGE,
    lambda lo, hi: hi + YEAR_MARGIN,
  ),
  # From child's death: marriage before child was born
  # Child born at earliest death - MAX_LIFESPAN
  (
    "child",
    "death",
    lambda lo, hi: lo - MAX_LIFESPAN - MAX_PARENT_AGE + MIN_MARRIAGE_AGE,
    lambda lo, hi: hi + YEAR_MARGIN,
  ),
  # From father's birth: target born at father_birth + MIN_PARENT_AGE
  # Target married at birth + MIN_MARRIAGE_AGE = father_birth + MIN_PARENT_AGE + MIN_MARRIAGE_AGE
  ("father", "birth", lambda lo, hi: lo + MIN_PARENT_AGE + MIN_MARRIAGE_AGE, None),
  # From father's death: target born <= father_death + margin
  # Target married <= birth + MAX_MARRIAGE_AGE = father_death + margin + MAX_MARRIAGE_AGE
  ("father", "death", None, lambda lo, hi: hi + YEAR_MARGIN + MAX_MARRIAGE_AGE),
  # From mother's birth: same logic as father
  ("mother", "birth", lambda lo, hi: lo + MIN_PARENT_AGE + MIN_MARRIAGE_AGE, None),
  # From mother's death: same logic as father
  ("mother", "death", None, lambda lo, hi: hi + YEAR_MARGIN + MAX_MARRIAGE_AGE),
  # From spouse's father's birth: spouse born at spouse_father_birth + MIN_PARENT_AGE
  # Spouse married at MIN_MARRIAGE_AGE, so marriage >= spouse_father_birth + MIN_PARENT_AGE + MIN_MARRIAGE_AGE
  ("spouse_father", "birth", lambda lo, hi: lo + MIN_PARENT_AGE + MIN_MARRIAGE_AGE, None),
  # From spouse's mother's birth: same logic
  ("spouse_mother", "birth", lambda lo, hi: lo + MIN_PARENT_AGE + MIN_MARRIAGE_AGE, None),
]

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================


def infer_birth_years(person: "PersonSearchContext") -> list[int]:
  """Infer all possible birth years from a person's own facts.

  Sources:
  - Direct birth_years
  - Datestamped ages: birth_year = event_year - age
  """
  years: set[int] = set(person.birth_years)

  for age, event_date in person.datestamped_ages:
    years.add(event_date.year - age)

  return sorted(years)


def infer_death_years(person: "PersonSearchContext") -> list[int]:
  """Infer all possible death years from a person's own facts.

  Sources:
  - Direct death_years
  """
  return list(person.death_years)


def infer_marriage_years(person: "PersonSearchContext") -> list[int]:
  """Infer all possible marriage years from a person's own facts.

  Sources:
  - Direct marriage_years
  """
  return list(person.marriage_years)


def _get_person(ctx: "SearchContext", person_key: str) -> "PersonSearchContext | None":
  """Get a person from the search context by key."""
  if person_key == "target":
    return ctx.target
  elif person_key == "father":
    return ctx.father
  elif person_key == "mother":
    return ctx.mother
  elif person_key == "spouse":
    return ctx.spouse
  elif person_key == "child":
    return ctx.child
  elif person_key == "spouse_father":
    return ctx.spouse_father
  elif person_key == "spouse_mother":
    return ctx.spouse_mother
  return None


def _get_years(person: "PersonSearchContext", fact_key: str) -> list[int]:
  """Get years for a fact type from a person, including datestamped ages for birth."""
  if fact_key == "birth":
    return infer_birth_years(person)
  elif fact_key == "death":
    return infer_death_years(person)
  elif fact_key == "marriage":
    return infer_marriage_years(person)
  return []


def _apply_rules(ctx: "SearchContext", rules: list[InferenceRule]) -> tuple[int | None, int | None]:
  """Apply inference rules to compute year bounds.

  Each rule specifies:
  - Which person to get facts from
  - Which fact type to use
  - Functions to compute lower/upper bounds from the fact's years

  Returns the tightest (max lower, min upper) bounds from all applicable rules.
  """
  lower_bounds: list[int] = []
  upper_bounds: list[int] = []

  for person_key, fact_key, lower_fn, upper_fn in rules:
    person = _get_person(ctx, person_key)
    if person is None:
      continue

    years = _get_years(person, fact_key)
    if not years:
      continue

    min_year = min(years)
    max_year = max(years)

    if lower_fn is not None:
      bound = lower_fn(min_year, max_year)
      if bound is not None:
        lower_bounds.append(bound)

    if upper_fn is not None:
      bound = upper_fn(min_year, max_year)
      if bound is not None:
        upper_bounds.append(bound)

  year_start = max(lower_bounds) if lower_bounds else None
  year_end = min(upper_bounds) if upper_bounds else None

  return year_start, year_end


# =============================================================================
# PUBLIC API
# =============================================================================


def infer_year_range(ctx: "SearchContext") -> tuple[int | None, int | None]:
  """Infer year range for searching based on known facts.

  Args:
      ctx: SearchContext with target person and family member facts

  Returns:
      (year_start, year_end) tuple, either or both may be None if unknown
  """
  if ctx.target_event == graph_models.EventType.BIRTH:
    return infer_birth_year_bounds(ctx)
  elif ctx.target_event == graph_models.EventType.DEATH:
    return infer_death_year_bounds(ctx)
  elif ctx.target_event == graph_models.EventType.MARRIAGE:
    return infer_marriage_year_bounds(ctx)
  return None, None


def infer_birth_year_bounds(ctx: "SearchContext") -> tuple[int | None, int | None]:
  """Infer bounds on target's birth year from all available facts."""
  return _apply_rules(ctx, BIRTH_INFERENCE_RULES)


def infer_death_year_bounds(ctx: "SearchContext") -> tuple[int | None, int | None]:
  """Infer bounds on target's death year from all available facts."""
  return _apply_rules(ctx, DEATH_INFERENCE_RULES)


def infer_marriage_year_bounds(ctx: "SearchContext") -> tuple[int | None, int | None]:
  """Infer bounds on target's marriage year from all available facts."""
  return _apply_rules(ctx, MARRIAGE_INFERENCE_RULES)
