"""Year range inference for searching historical records.

Infers reasonable year bounds for API queries based on known facts
about a person and their family relationships.
"""

from dataclasses import dataclass

# Base assumptions for genealogical constraints
MIN_PARENT_AGE = 15  # Earliest age a person can have children
MAX_PARENT_AGE = 50  # Latest age a person can have children
MIN_MARRIAGE_AGE = 15  # Earliest age to marry
MAX_MARRIAGE_AGE = 60  # Latest age to marry
MAX_LIFESPAN = 100  # Maximum age a person can live
YEAR_MARGIN = 1  # Margin for date imprecision in records


@dataclass
class PersonYears:
    """Known years for a person."""
    birth_years: list[int]
    death_years: list[int]
    marriage_years: list[int]


@dataclass
class CoupleYears:
    """Known years for all people in a couple context."""
    husband: PersonYears | None = None
    wife: PersonYears | None = None
    child: PersonYears | None = None
    husband_father: PersonYears | None = None
    husband_mother: PersonYears | None = None
    wife_father: PersonYears | None = None
    wife_mother: PersonYears | None = None


@dataclass
class InferredYears:
    """Inferred year ranges for a couple."""
    birth_husband: tuple[int | None, int | None] = (None, None)
    birth_wife: tuple[int | None, int | None] = (None, None)
    death_husband: tuple[int | None, int | None] = (None, None)
    death_wife: tuple[int | None, int | None] = (None, None)
    marriage: tuple[int | None, int | None] = (None, None)


def _bounds(years: list[int]) -> tuple[int, int] | None:
    """Get min/max from years list, or None if empty."""
    if not years:
        return None
    return (min(years), max(years))


def _infer_birth_bounds(
    target: PersonYears | None,
    father: PersonYears | None,
    mother: PersonYears | None,
    spouse: PersonYears | None,
    child: PersonYears | None,
) -> tuple[int | None, int | None]:
    """Infer bounds on a person's birth year."""
    lower_bounds: list[int] = []
    upper_bounds: list[int] = []

    # From target's own birth
    if target and (b := _bounds(target.birth_years)):
        lower_bounds.append(b[0] - YEAR_MARGIN)
        upper_bounds.append(b[1] + YEAR_MARGIN)

    # From target's marriage
    if target and (b := _bounds(target.marriage_years)):
        lower_bounds.append(b[0] - MAX_MARRIAGE_AGE)
        upper_bounds.append(b[1] - MIN_MARRIAGE_AGE)

    # From father's birth
    if father and (b := _bounds(father.birth_years)):
        lower_bounds.append(b[0] + MIN_PARENT_AGE)
        upper_bounds.append(b[1] + MAX_PARENT_AGE)

    # From father's death
    if father and (b := _bounds(father.death_years)):
        upper_bounds.append(b[1] + YEAR_MARGIN)

    # From mother's birth
    if mother and (b := _bounds(mother.birth_years)):
        lower_bounds.append(b[0] + MIN_PARENT_AGE)
        upper_bounds.append(b[1] + MAX_PARENT_AGE)

    # From mother's death
    if mother and (b := _bounds(mother.death_years)):
        upper_bounds.append(b[1] + YEAR_MARGIN)

    # From child's birth
    if child and (b := _bounds(child.birth_years)):
        lower_bounds.append(b[0] - MAX_PARENT_AGE)
        upper_bounds.append(b[1] - MIN_PARENT_AGE)

    # From spouse's birth (marriage constrains birth)
    if spouse and (b := _bounds(spouse.birth_years)):
        lower_bounds.append(b[0] + MIN_MARRIAGE_AGE - MAX_MARRIAGE_AGE)
        upper_bounds.append(b[1] + MAX_MARRIAGE_AGE - MIN_MARRIAGE_AGE)

    # From spouse's marriage
    if spouse and (b := _bounds(spouse.marriage_years)):
        lower_bounds.append(b[0] - MAX_MARRIAGE_AGE)
        upper_bounds.append(b[1] - MIN_MARRIAGE_AGE)

    year_start = max(lower_bounds) if lower_bounds else None
    year_end = min(upper_bounds) if upper_bounds else None
    return (year_start, year_end)


def _infer_death_bounds(
    target: PersonYears | None,
    father: PersonYears | None,
    mother: PersonYears | None,
    child: PersonYears | None,
) -> tuple[int | None, int | None]:
    """Infer bounds on a person's death year."""
    lower_bounds: list[int] = []
    upper_bounds: list[int] = []

    # From target's own death
    if target and (b := _bounds(target.death_years)):
        lower_bounds.append(b[0] - YEAR_MARGIN)
        upper_bounds.append(b[1] + YEAR_MARGIN)

    # From target's birth
    if target and (b := _bounds(target.birth_years)):
        lower_bounds.append(b[0] + MIN_PARENT_AGE)
        upper_bounds.append(b[1] + MAX_LIFESPAN)

    # From target's marriage
    if target and (b := _bounds(target.marriage_years)):
        lower_bounds.append(b[0])
        upper_bounds.append(b[1] + MAX_LIFESPAN - MIN_MARRIAGE_AGE)

    # From child's birth
    if child and (b := _bounds(child.birth_years)):
        lower_bounds.append(b[0] - YEAR_MARGIN)
        upper_bounds.append(b[1] + MAX_LIFESPAN - MIN_PARENT_AGE)

    # From father's birth
    if father and (b := _bounds(father.birth_years)):
        lower_bounds.append(b[0] + MIN_PARENT_AGE + MIN_PARENT_AGE)
        upper_bounds.append(b[1] + MAX_PARENT_AGE + MAX_LIFESPAN)

    # From mother's birth
    if mother and (b := _bounds(mother.birth_years)):
        lower_bounds.append(b[0] + MIN_PARENT_AGE + MIN_PARENT_AGE)
        upper_bounds.append(b[1] + MAX_PARENT_AGE + MAX_LIFESPAN)

    year_start = max(lower_bounds) if lower_bounds else None
    year_end = min(upper_bounds) if upper_bounds else None
    return (year_start, year_end)


def _infer_marriage_bounds(
    husband: PersonYears | None,
    wife: PersonYears | None,
    child: PersonYears | None,
    husband_father: PersonYears | None,
    husband_mother: PersonYears | None,
    wife_father: PersonYears | None,
    wife_mother: PersonYears | None,
) -> tuple[int | None, int | None]:
    """Infer bounds on the couple's marriage year."""
    lower_bounds: list[int] = []
    upper_bounds: list[int] = []

    # From husband's birth
    if husband and (b := _bounds(husband.birth_years)):
        lower_bounds.append(b[0] + MIN_MARRIAGE_AGE)
        upper_bounds.append(b[1] + MAX_MARRIAGE_AGE)

    # From husband's death
    if husband and (b := _bounds(husband.death_years)):
        upper_bounds.append(b[1])

    # From wife's birth
    if wife and (b := _bounds(wife.birth_years)):
        lower_bounds.append(b[0] + MIN_MARRIAGE_AGE)
        upper_bounds.append(b[1] + MAX_MARRIAGE_AGE)

    # From wife's death
    if wife and (b := _bounds(wife.death_years)):
        upper_bounds.append(b[1])

    # From child's birth
    if child and (b := _bounds(child.birth_years)):
        lower_bounds.append(b[0] - MAX_PARENT_AGE + MIN_MARRIAGE_AGE)
        upper_bounds.append(b[1] + YEAR_MARGIN)

    # From husband's father's birth
    if husband_father and (b := _bounds(husband_father.birth_years)):
        lower_bounds.append(b[0] + MIN_PARENT_AGE + MIN_MARRIAGE_AGE)

    # From husband's mother's birth
    if husband_mother and (b := _bounds(husband_mother.birth_years)):
        lower_bounds.append(b[0] + MIN_PARENT_AGE + MIN_MARRIAGE_AGE)

    # From wife's father's birth
    if wife_father and (b := _bounds(wife_father.birth_years)):
        lower_bounds.append(b[0] + MIN_PARENT_AGE + MIN_MARRIAGE_AGE)

    # From wife's mother's birth
    if wife_mother and (b := _bounds(wife_mother.birth_years)):
        lower_bounds.append(b[0] + MIN_PARENT_AGE + MIN_MARRIAGE_AGE)

    year_start = max(lower_bounds) if lower_bounds else None
    year_end = min(upper_bounds) if upper_bounds else None
    return (year_start, year_end)


def infer_years(ctx: CoupleYears) -> InferredYears:
    """Infer all year ranges for a couple from known facts."""
    return InferredYears(
        birth_husband=_infer_birth_bounds(
            ctx.husband, ctx.husband_father, ctx.husband_mother, ctx.wife, ctx.child
        ),
        birth_wife=_infer_birth_bounds(
            ctx.wife, ctx.wife_father, ctx.wife_mother, ctx.husband, ctx.child
        ),
        death_husband=_infer_death_bounds(
            ctx.husband, ctx.husband_father, ctx.husband_mother, ctx.child
        ),
        death_wife=_infer_death_bounds(
            ctx.wife, ctx.wife_father, ctx.wife_mother, ctx.child
        ),
        marriage=_infer_marriage_bounds(
            ctx.husband, ctx.wife, ctx.child,
            ctx.husband_father, ctx.husband_mother,
            ctx.wife_father, ctx.wife_mother,
        ),
    )
