from dataclasses import dataclass

from semitree.core import models, graph_ops

MIN_PARENT_AGE = 15
MAX_PARENT_AGE = 50
MIN_MARRIAGE_AGE = 15
MAX_MARRIAGE_AGE = 60
MAX_LIFESPAN = 100
YEAR_MARGIN = 1


@dataclass
class PersonYears:
    birth_years: list[int]
    death_years: list[int]
    marriage_years: list[int]


@dataclass
class CoupleYears:
    husband: PersonYears | None = None
    wife: PersonYears | None = None
    child: PersonYears | None = None
    husband_father: PersonYears | None = None
    husband_mother: PersonYears | None = None
    wife_father: PersonYears | None = None
    wife_mother: PersonYears | None = None


@dataclass
class InferredYears:
    birth_husband: tuple[int | None, int | None] = (None, None)
    birth_wife: tuple[int | None, int | None] = (None, None)
    death_husband: tuple[int | None, int | None] = (None, None)
    death_wife: tuple[int | None, int | None] = (None, None)
    marriage: tuple[int | None, int | None] = (None, None)


def _bounds(years: list[int]) -> tuple[int, int] | None:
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
    lower_bounds: list[int] = []
    upper_bounds: list[int] = []

    if target and (b := _bounds(target.birth_years)):
        lower_bounds.append(b[0] - YEAR_MARGIN)
        upper_bounds.append(b[1] + YEAR_MARGIN)

    if target and (b := _bounds(target.marriage_years)):
        lower_bounds.append(b[0] - MAX_MARRIAGE_AGE)
        upper_bounds.append(b[1] - MIN_MARRIAGE_AGE)

    if father and (b := _bounds(father.birth_years)):
        lower_bounds.append(b[0] + MIN_PARENT_AGE)
        upper_bounds.append(b[1] + MAX_PARENT_AGE)

    if father and (b := _bounds(father.death_years)):
        upper_bounds.append(b[1] + YEAR_MARGIN)

    if mother and (b := _bounds(mother.birth_years)):
        lower_bounds.append(b[0] + MIN_PARENT_AGE)
        upper_bounds.append(b[1] + MAX_PARENT_AGE)

    if mother and (b := _bounds(mother.death_years)):
        upper_bounds.append(b[1] + YEAR_MARGIN)

    if child and (b := _bounds(child.birth_years)):
        lower_bounds.append(b[0] - MAX_PARENT_AGE)
        upper_bounds.append(b[1] - MIN_PARENT_AGE)

    if spouse and (b := _bounds(spouse.birth_years)):
        lower_bounds.append(b[0] + MIN_MARRIAGE_AGE - MAX_MARRIAGE_AGE)
        upper_bounds.append(b[1] + MAX_MARRIAGE_AGE - MIN_MARRIAGE_AGE)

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
    lower_bounds: list[int] = []
    upper_bounds: list[int] = []

    if target and (b := _bounds(target.death_years)):
        lower_bounds.append(b[0] - YEAR_MARGIN)
        upper_bounds.append(b[1] + YEAR_MARGIN)

    if target and (b := _bounds(target.birth_years)):
        lower_bounds.append(b[0] + MIN_PARENT_AGE)
        upper_bounds.append(b[1] + MAX_LIFESPAN)

    if target and (b := _bounds(target.marriage_years)):
        lower_bounds.append(b[0])
        upper_bounds.append(b[1] + MAX_LIFESPAN - MIN_MARRIAGE_AGE)

    if child and (b := _bounds(child.birth_years)):
        lower_bounds.append(b[0] - YEAR_MARGIN)
        upper_bounds.append(b[1] + MAX_LIFESPAN - MIN_PARENT_AGE)

    if father and (b := _bounds(father.birth_years)):
        lower_bounds.append(b[0] + MIN_PARENT_AGE + MIN_PARENT_AGE)
        upper_bounds.append(b[1] + MAX_PARENT_AGE + MAX_LIFESPAN)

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
    lower_bounds: list[int] = []
    upper_bounds: list[int] = []

    if husband and (b := _bounds(husband.birth_years)):
        lower_bounds.append(b[0] + MIN_MARRIAGE_AGE)
        upper_bounds.append(b[1] + MAX_MARRIAGE_AGE)

    if husband and (b := _bounds(husband.death_years)):
        upper_bounds.append(b[1])

    if wife and (b := _bounds(wife.birth_years)):
        lower_bounds.append(b[0] + MIN_MARRIAGE_AGE)
        upper_bounds.append(b[1] + MAX_MARRIAGE_AGE)

    if wife and (b := _bounds(wife.death_years)):
        upper_bounds.append(b[1])

    if child and (b := _bounds(child.birth_years)):
        lower_bounds.append(b[0] - MAX_PARENT_AGE + MIN_MARRIAGE_AGE)
        upper_bounds.append(b[1] + YEAR_MARGIN)

    if husband_father and (b := _bounds(husband_father.birth_years)):
        lower_bounds.append(b[0] + MIN_PARENT_AGE + MIN_MARRIAGE_AGE)

    if husband_mother and (b := _bounds(husband_mother.birth_years)):
        lower_bounds.append(b[0] + MIN_PARENT_AGE + MIN_MARRIAGE_AGE)

    if wife_father and (b := _bounds(wife_father.birth_years)):
        lower_bounds.append(b[0] + MIN_PARENT_AGE + MIN_MARRIAGE_AGE)

    if wife_mother and (b := _bounds(wife_mother.birth_years)):
        lower_bounds.append(b[0] + MIN_PARENT_AGE + MIN_MARRIAGE_AGE)

    year_start = max(lower_bounds) if lower_bounds else None
    year_end = min(upper_bounds) if upper_bounds else None
    return (year_start, year_end)


def infer_years(ctx: CoupleYears) -> InferredYears:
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


def _build_person_years(graph: models.Graph, person_id: str) -> PersonYears:
    return PersonYears(
        birth_years=graph_ops.person_birth_years(graph, person_id),
        death_years=graph_ops.person_death_years(graph, person_id),
        marriage_years=graph_ops.person_marriage_years(graph, person_id),
    )


def _build_couple_years(graph: models.Graph, husband_id: str, wife_id: str) -> CoupleYears:
    ctx = CoupleYears(
        husband=_build_person_years(graph, husband_id),
        wife=_build_person_years(graph, wife_id),
    )

    child_id = graph_ops.get_person_child(graph, husband_id)
    if child_id:
        ctx.child = _build_person_years(graph, child_id)

    husband_father, husband_mother = graph_ops.get_person_parents(graph, husband_id)
    if husband_father:
        ctx.husband_father = _build_person_years(graph, husband_father)
    if husband_mother:
        ctx.husband_mother = _build_person_years(graph, husband_mother)

    wife_father, wife_mother = graph_ops.get_person_parents(graph, wife_id)
    if wife_father:
        ctx.wife_father = _build_person_years(graph, wife_father)
    if wife_mother:
        ctx.wife_mother = _build_person_years(graph, wife_mother)

    return ctx


def infer_couple_years(graph: models.Graph, husband_id: str, wife_id: str) -> InferredYears:
    ctx = _build_couple_years(graph, husband_id, wife_id)
    return infer_years(ctx)
