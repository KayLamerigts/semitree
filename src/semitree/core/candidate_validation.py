from dataclasses import dataclass

from semitree.core import models
from semitree.core.name_matching import samish_name


@dataclass
class ValidationContext:
    expected_event_type: models.EventType
    expected_sex: models.Sex
    target_role: models.Role
    known_names: list[models.Name]
    known_birth_years: list[int]
    known_spouse_names: list[models.Name]
    known_father_names: list[models.Name]
    known_mother_names: list[models.Name]
    known_spouse_father_names: list[models.Name]
    known_spouse_mother_names: list[models.Name]


def extract_name_object_for_role(source: models.Source, role: models.Role) -> models.Name | None:
    for fact in source.role_facts:
        if isinstance(fact, models.NameFact) and fact.role == role:
            return fact.value
    return None


def _extract_sex_for_role(source: models.Source, role: models.Role) -> models.Sex | None:
    for fact in source.role_facts:
        if isinstance(fact, models.SexFact) and fact.role == role:
            return fact.value
    return None


def _extract_age_for_role(source: models.Source, role: models.Role) -> int | None:
    for fact in source.role_facts:
        if isinstance(fact, models.AgeYearsFact) and fact.role == role:
            return fact.value
    return None


def can_reject_from_search_result(
    doc: dict, expected_names: list[models.Name], expected_role: str
) -> bool:
    doc_relation = doc.get("relationtype", "")
    if doc_relation and doc_relation != expected_role:
        return True

    person_name = doc.get("personname", "")
    if person_name and expected_names:
        person_name_lower = person_name.lower()
        found_match = False
        for name in expected_names:
            if name.last.lower() in person_name_lower:
                found_match = True
                break
        if not found_match:
            return True

    return False


def _validate_target_name(
    source: models.Source, target_role: models.Role, known_names: list[models.Name]
) -> bool:
    if not known_names:
        return True

    target_name = extract_name_object_for_role(source, target_role)
    if not target_name:
        return False

    for known in known_names:
        if samish_name(target_name, known):
            return True
    return False


def _validate_target_sex(
    source: models.Source, target_role: models.Role, expected_sex: models.Sex
) -> bool:
    source_sex = _extract_sex_for_role(source, target_role)
    if source_sex is None:
        return True
    return source_sex == expected_sex


def _validate_target_age(
    source: models.Source,
    target_role: models.Role,
    event_year: int | None,
    known_birth_years: list[int],
) -> bool:
    if not known_birth_years or not event_year:
        return True

    age = _extract_age_for_role(source, target_role)
    if age is None:
        return True

    implied_birth_year = event_year - age

    # Allow +/- 5 years tolerance
    for birth_year in known_birth_years:
        if abs(implied_birth_year - birth_year) <= 5:
            return True

    return False


def _validate_name_match(
    source: models.Source, role: models.Role, known_names: list[models.Name]
) -> bool:
    if not known_names:
        return True

    source_name = extract_name_object_for_role(source, role)
    if not source_name:
        return True

    for known in known_names:
        if samish_name(source_name, known, last_only=True):
            return True
    return False


def _validate_completeness(source: models.Source) -> bool:
    # Must have event year
    if not source.event or not source.event.date:
        return False

    if source.event_type == models.EventType.BIRTH:
        if not extract_name_object_for_role(source, models.Role.CHILD):
            return False
        if not extract_name_object_for_role(source, models.Role.FATHER):
            return False
        if not extract_name_object_for_role(source, models.Role.MOTHER):
            return False

    elif source.event_type == models.EventType.DEATH:
        if not extract_name_object_for_role(source, models.Role.DECEASED):
            return False
        # Father and mother optional for death (often missing for elderly)

    elif source.event_type == models.EventType.MARRIAGE:
        if not extract_name_object_for_role(source, models.Role.HUSBAND):
            return False
        if not extract_name_object_for_role(source, models.Role.WIFE):
            return False
        # Parent names optional for marriage

    return True


def validate_source(source: models.Source, ctx: ValidationContext) -> bool:
    if source.event_type != ctx.expected_event_type:
        return False

    if not _validate_completeness(source):
        return False

    if not _validate_target_name(source, ctx.target_role, ctx.known_names):
        return False

    if not _validate_target_sex(source, ctx.target_role, ctx.expected_sex):
        return False

    event_year = source.event.date.year if source.event and source.event.date else None
    if not _validate_target_age(source, ctx.target_role, event_year, ctx.known_birth_years):
        return False

    if ctx.expected_event_type in (models.EventType.BIRTH, models.EventType.DEATH):
        if not _validate_name_match(source, models.Role.FATHER, ctx.known_father_names):
            return False
        if not _validate_name_match(source, models.Role.MOTHER, ctx.known_mother_names):
            return False

    if ctx.expected_event_type == models.EventType.MARRIAGE:
        spouse_role = models.Role.WIFE if ctx.target_role == models.Role.HUSBAND else models.Role.HUSBAND
        if not _validate_name_match(source, spouse_role, ctx.known_spouse_names):
            return False

        if ctx.target_role == models.Role.HUSBAND:
            if not _validate_name_match(source, models.Role.HUSBAND_FATHER, ctx.known_father_names):
                return False
            if not _validate_name_match(source, models.Role.HUSBAND_MOTHER, ctx.known_mother_names):
                return False
            if not _validate_name_match(source, models.Role.WIFE_FATHER, ctx.known_spouse_father_names):
                return False
            if not _validate_name_match(source, models.Role.WIFE_MOTHER, ctx.known_spouse_mother_names):
                return False
        else:
            if not _validate_name_match(source, models.Role.WIFE_FATHER, ctx.known_father_names):
                return False
            if not _validate_name_match(source, models.Role.WIFE_MOTHER, ctx.known_mother_names):
                return False
            if not _validate_name_match(source, models.Role.HUSBAND_FATHER, ctx.known_spouse_father_names):
                return False
            if not _validate_name_match(source, models.Role.HUSBAND_MOTHER, ctx.known_spouse_mother_names):
                return False

    return True
