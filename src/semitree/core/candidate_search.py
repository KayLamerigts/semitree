"""Search for candidate source records from OpenArchieven.

This module handles searching for potential source records that could match
a person's birth, death, or marriage. Results are ranked by location match
and returned for user selection.
"""

from dataclasses import dataclass

from semitree.core import models, graph, oa_client, oa_parsing, year_inference, cbg_client
from semitree.core.name_matching import samish_name


@dataclass
class CandidateRoleFact:
    """A single fact about a role in a candidate source."""

    role: str
    fact_type: str
    value: str


@dataclass
class Candidate:
    """A candidate source record for display."""

    source_id: str
    url: str
    event_type: str
    event_date: str | None
    event_place: str | None
    role_facts: list[CandidateRoleFact]


# Slot configuration: (event_type, role, record_type, relation_type, is_father)
SLOT_CONFIG: dict[str, tuple[models.EventType, models.Role, str, str, bool]] = {
    "birth_father": (models.EventType.BIRTH, models.Role.CHILD, "BS Geboorte", "Kind", True),
    "birth_mother": (models.EventType.BIRTH, models.Role.CHILD, "BS Geboorte", "Kind", False),
    "death_father": (models.EventType.DEATH, models.Role.DECEASED, "BS Overlijden", "Overledene", True),
    "death_mother": (models.EventType.DEATH, models.Role.DECEASED, "BS Overlijden", "Overledene", False),
    "marriage": (models.EventType.MARRIAGE, models.Role.HUSBAND, "BS Huwelijk", "Bruidegom", True),
}


def _format_date(date: models.Date | None) -> str | None:
    """Format a date for display."""
    if date is None:
        return None
    parts = [str(date.year)]
    if date.month:
        parts.insert(0, f"{date.month:02d}")
    if date.day:
        parts.insert(0, f"{date.day:02d}")
    return "-".join(parts)


def _format_name(name: models.Name | None) -> str | None:
    """Format a name for display."""
    if name is None:
        return None
    parts = [name.first] if name.first else []
    if name.second:
        parts.append(name.second)
    if name.prefix:
        parts.append(name.prefix)
    if name.last:
        parts.append(name.last)
    return " ".join(parts) if parts else None


def _extract_name_for_role(source: models.Source, role: models.Role) -> str | None:
    """Extract formatted name from source for a given role."""
    for fact in source.role_facts:
        if isinstance(fact, models.NameFact) and fact.role == role:
            return _format_name(fact.value)
    return None


def _extract_name_object_for_role(source: models.Source, role: models.Role) -> models.Name | None:
    """Extract Name object from source for a given role."""
    for fact in source.role_facts:
        if isinstance(fact, models.NameFact) and fact.role == role:
            return fact.value
    return None


def _spouse_name_matches(source: models.Source, spouse_role: models.Role, known_names: list[models.Name]) -> bool:
    """Check if the spouse name in the source matches any known spouse names."""
    if not known_names:
        return True  # No known names to filter by
    spouse_name = _extract_name_object_for_role(source, spouse_role)
    if not spouse_name:
        return False  # No spouse in source, doesn't match
    for known in known_names:
        if samish_name(spouse_name, known, last_only=True):
            return True
    return False


def _extract_age_for_role(source: models.Source, role: models.Role) -> int | None:
    """Extract age from source for a given role."""
    for fact in source.role_facts:
        if isinstance(fact, models.AgeYearsFact) and fact.role == role:
            return fact.value
    return None




def _build_person_years(g: models.Graph, person_id: str) -> year_inference.PersonYears:
    """Build PersonYears from the graph for year inference."""
    return year_inference.PersonYears(
        birth_years=graph.person_birth_years(g, person_id),
        death_years=graph.person_death_years(g, person_id),
        marriage_years=graph.person_marriage_years(g, person_id),
    )


def _build_couple_years(g: models.Graph, husband_id: str, wife_id: str) -> year_inference.CoupleYears:
    """Build CoupleYears from the graph for year inference."""
    ctx = year_inference.CoupleYears(
        husband=_build_person_years(g, husband_id),
        wife=_build_person_years(g, wife_id),
    )

    # Get child
    child_id = g.child_map.get(husband_id)
    if child_id:
        ctx.child = _build_person_years(g, child_id)

    # Get husband's parents
    husband_father_id = g.father_map.get(husband_id)
    husband_mother_id = g.mother_map.get(husband_id)
    if husband_father_id:
        ctx.husband_father = _build_person_years(g, husband_father_id)
    if husband_mother_id:
        ctx.husband_mother = _build_person_years(g, husband_mother_id)

    # Get wife's parents
    wife_father_id = g.father_map.get(wife_id)
    wife_mother_id = g.mother_map.get(wife_id)
    if wife_father_id:
        ctx.wife_father = _build_person_years(g, wife_father_id)
    if wife_mother_id:
        ctx.wife_mother = _build_person_years(g, wife_mother_id)

    return ctx


def _get_year_range_for_slot(
    inferred: year_inference.InferredYears, slot: str
) -> tuple[int | None, int | None]:
    """Get the inferred year range for a specific slot."""
    if slot == "birth_father":
        return inferred.birth_husband
    elif slot == "birth_mother":
        return inferred.birth_wife
    elif slot == "death_father":
        return inferred.death_husband
    elif slot == "death_mother":
        return inferred.death_wife
    elif slot == "marriage":
        return inferred.marriage
    return (None, None)


def _places_match(place1: str, place2: str) -> bool:
    """Check if two place names match (case-insensitive, fuzzy)."""
    p1 = place1.lower().strip()
    p2 = place2.lower().strip()
    # Exact match
    if p1 == p2:
        return True
    # One contains the other (e.g., "Maastricht" matches "Gemeente Maastricht")
    if p1 in p2 or p2 in p1:
        return True
    return False


def _rank_candidate(
    candidate: Candidate,
    known_places: list[str],
    year_start: int | None,
    year_end: int | None,
) -> tuple[int, int]:
    """Return a ranking tuple (lower is better): (place_rank, date_proximity).

    place_rank: 0 if matches known place, 1 otherwise
    date_proximity: distance from middle of year range (0 if no date)
    """
    # Place ranking
    place_rank = 1
    if candidate.event_place and known_places:
        for known_place in known_places:
            if _places_match(candidate.event_place, known_place):
                place_rank = 0
                break

    # Date proximity to middle of range
    date_proximity = 0
    if candidate.event_date and year_start and year_end:
        try:
            # Extract year from date string (format: YYYY or DD-MM-YYYY or MM-YYYY)
            parts = candidate.event_date.split("-")
            event_year = int(parts[-1]) if len(parts[-1]) == 4 else int(parts[0])
            middle = (year_start + year_end) // 2
            date_proximity = abs(event_year - middle)
        except (ValueError, IndexError):
            pass

    return (place_rank, date_proximity)


# =============================================================================
# Name Variant Generation
# =============================================================================


def _get_search_names(known_names: list[models.Name]) -> list[str]:
    """Generate all name variants for search.

    For each known name, generates:
    1. Full name: "Jan Lamerigts" (first + last)
    2. Last name only: "Lamerigts" (handles records where first name differs)
    3. CBG alternatives: "Lamerichs", "Lamerix" (from CBG API)
    """
    search_names: list[str] = []
    seen_lastnames: set[str] = set()

    for name in known_names:
        # 1. Full name
        full_name = f"{name.first} {name.last}"
        if full_name not in search_names:
            search_names.append(full_name)

        # 2 & 3. Last name + CBG alternatives (deduplicated)
        if name.last and name.last.lower() not in seen_lastnames:
            seen_lastnames.add(name.last.lower())
            search_names.append(name.last)  # Last name only
            # CBG alternatives
            for alt in cbg_client.get_alternative_lastnames(name.last):
                if alt.lower() not in seen_lastnames:
                    seen_lastnames.add(alt.lower())
                    search_names.append(alt)

    return search_names


# =============================================================================
# Validation Context
# =============================================================================


@dataclass
class ValidationContext:
    """Context for validating a candidate source."""

    expected_event_type: models.EventType
    expected_sex: models.Sex
    target_role: models.Role
    known_names: list[models.Name]  # Target person's names
    known_birth_years: list[int]  # For age validation
    # For marriage
    known_spouse_names: list[models.Name]
    # Parents of target
    known_father_names: list[models.Name]
    known_mother_names: list[models.Name]
    # Spouse's parents (for marriage)
    known_spouse_father_names: list[models.Name]
    known_spouse_mother_names: list[models.Name]


# =============================================================================
# Phase 1: Quick rejection from search result
# =============================================================================


def _can_reject_from_search_result(
    doc: dict, expected_names: list[models.Name], expected_role: str
) -> bool:
    """Quick rejection based on API search result fields.

    Returns True if the doc should be rejected (doesn't match).
    """
    # Check relationtype matches expected role
    doc_relation = doc.get("relationtype", "")
    if doc_relation and doc_relation != expected_role:
        return True  # Reject - wrong relation type

    # Check personname field against expected names
    person_name = doc.get("personname", "")
    if person_name and expected_names:
        # Parse the person name string into parts
        # Format is usually "Firstname Lastname" or "Lastname, Firstname"
        person_name_lower = person_name.lower()
        # Check if any expected name's last name appears in the person name
        found_match = False
        for name in expected_names:
            if name.last.lower() in person_name_lower:
                found_match = True
                break
        if not found_match:
            return True  # Reject - name doesn't match

    return False  # Don't reject


# =============================================================================
# Phase 2: Full source validation
# =============================================================================


def _extract_sex_for_role(source: models.Source, role: models.Role) -> models.Sex | None:
    """Extract sex from source for a given role."""
    for fact in source.role_facts:
        if isinstance(fact, models.SexFact) and fact.role == role:
            return fact.value
    return None


def _validate_target_name(
    source: models.Source, target_role: models.Role, known_names: list[models.Name]
) -> bool:
    """Target name must fuzzy-match one of the known names."""
    if not known_names:
        return True  # No names to check against

    target_name = _extract_name_object_for_role(source, target_role)
    if not target_name:
        return False  # No target name in source

    for known in known_names:
        if samish_name(target_name, known):  # Full name match (not last_only)
            return True
    return False


def _validate_target_sex(
    source: models.Source, target_role: models.Role, expected_sex: models.Sex
) -> bool:
    """If source has SexFact for target, must match expected sex."""
    source_sex = _extract_sex_for_role(source, target_role)
    if source_sex is None:
        return True  # No sex fact, can't reject
    return source_sex == expected_sex


def _validate_target_age(
    source: models.Source,
    target_role: models.Role,
    event_year: int | None,
    known_birth_years: list[int],
) -> bool:
    """If source has age, implied birth year must be plausible."""
    if not known_birth_years or not event_year:
        return True  # Can't validate

    age = _extract_age_for_role(source, target_role)
    if age is None:
        return True  # No age fact, can't reject

    # Implied birth year from age
    implied_birth_year = event_year - age

    # Check if implied birth year is within reasonable range of known birth years
    # Allow +/- 5 years tolerance
    for birth_year in known_birth_years:
        if abs(implied_birth_year - birth_year) <= 5:
            return True

    return False


def _validate_name_match(
    source: models.Source, role: models.Role, known_names: list[models.Name]
) -> bool:
    """Check if name for role matches any known names (last_only + CBG OK)."""
    if not known_names:
        return True  # No known names = OK (if known, must match)

    source_name = _extract_name_object_for_role(source, role)
    if not source_name:
        return True  # No name in source = OK (can't reject)

    for known in known_names:
        if samish_name(source_name, known, last_only=True):
            return True
    return False


def _validate_completeness(source: models.Source) -> bool:
    """Check required fields present by event type.

    Requirements:
    - BIRTH: child name, father name, mother name, event year
    - DEATH: deceased name, father name, mother name, event year
    - MARRIAGE: husband, wife, 4 parent names, event year
    """
    if not source.event or not source.event.date:
        return False  # Must have event year

    if source.event_type == models.EventType.BIRTH:
        if not _extract_name_object_for_role(source, models.Role.CHILD):
            return False
        if not _extract_name_object_for_role(source, models.Role.FATHER):
            return False
        if not _extract_name_object_for_role(source, models.Role.MOTHER):
            return False

    elif source.event_type == models.EventType.DEATH:
        if not _extract_name_object_for_role(source, models.Role.DECEASED):
            return False
        # Father and mother are optional for death records (often missing for elderly)

    elif source.event_type == models.EventType.MARRIAGE:
        if not _extract_name_object_for_role(source, models.Role.HUSBAND):
            return False
        if not _extract_name_object_for_role(source, models.Role.WIFE):
            return False
        # Parent names are optional for marriage (often missing)

    return True


def _validate_source(source: models.Source, ctx: ValidationContext) -> bool:
    """Full validation of parsed source."""
    # Event type must match
    if source.event_type != ctx.expected_event_type:
        return False

    # Completeness check
    if not _validate_completeness(source):
        return False

    # Target name must match (full name match)
    if not _validate_target_name(source, ctx.target_role, ctx.known_names):
        return False

    # Target sex must match if present
    if not _validate_target_sex(source, ctx.target_role, ctx.expected_sex):
        return False

    # Target age must be plausible if present
    event_year = source.event.date.year if source.event and source.event.date else None
    if not _validate_target_age(source, ctx.target_role, event_year, ctx.known_birth_years):
        return False

    # Validate parent names (if known, last_only + CBG OK)
    if ctx.expected_event_type in (models.EventType.BIRTH, models.EventType.DEATH):
        if not _validate_name_match(source, models.Role.FATHER, ctx.known_father_names):
            return False
        if not _validate_name_match(source, models.Role.MOTHER, ctx.known_mother_names):
            return False

    # Marriage-specific validation
    if ctx.expected_event_type == models.EventType.MARRIAGE:
        # Spouse name must match (if known)
        spouse_role = models.Role.WIFE if ctx.target_role == models.Role.HUSBAND else models.Role.HUSBAND
        if not _validate_name_match(source, spouse_role, ctx.known_spouse_names):
            return False

        # Target's parents (husband's parents if target is husband)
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


# =============================================================================
# Build Candidate from Source
# =============================================================================


def _format_fact_value(fact: models.RoleFact) -> str:
    """Format a role fact value for display."""
    if isinstance(fact, models.NameFact):
        return _format_name(fact.value) or ""
    elif isinstance(fact, models.SexFact):
        return fact.value.value  # "male" or "female"
    elif isinstance(fact, models.AgeYearsFact):
        return str(fact.value)
    elif isinstance(fact, models.ProfessionFact):
        return fact.value
    elif isinstance(fact, models.ResidenceFact):
        return fact.value
    elif isinstance(fact, (models.BirthFact, models.DeathFact, models.MarriageFact)):
        parts = []
        if fact.value.date:
            parts.append(_format_date(fact.value.date) or "")
        if fact.value.place:
            parts.append(fact.value.place)
        return " ".join(parts)
    return str(fact.value)


def _build_candidate_from_source(source: models.Source, archive: str, identifier: str) -> Candidate:
    """Build a Candidate from a validated Source."""
    role_facts: list[CandidateRoleFact] = []

    for fact in source.role_facts:
        role_facts.append(
            CandidateRoleFact(
                role=fact.role.value,
                fact_type=fact.fact_type.value,
                value=_format_fact_value(fact),
            )
        )

    return Candidate(
        source_id=f"{archive}:{identifier}",
        url=oa_client.build_record_url(archive, identifier),
        event_type=source.event_type.value,
        event_date=_format_date(source.event.date) if source.event else None,
        event_place=source.event.place if source.event else None,
        role_facts=role_facts,
    )


# =============================================================================
# Constants
# =============================================================================


TARGET_CANDIDATES = 10  # Narrow query if more than this many results


def _count_docs(results: list[tuple[str, dict, bool]]) -> int:
    """Count total docs across all result pages."""
    count = 0
    for _url, data, _from_cache in results:
        if data:
            count += len(data.get("response", {}).get("docs", []))
    return count


def _search_with_narrowing(
    search_name: str,
    record_type: str,
    relation_type: str,
    year_start: int | None,
    year_end: int | None,
    known_places: list[str],
) -> list[tuple[str, dict, bool]]:
    """Search with progressive narrowing until we have ≤TARGET_CANDIDATES docs.

    Narrowing levels (from widest to most specific):
    1. name + year_range
    2. + record_type
    3. + relation_type
    4. + place (first known place)
    """
    # Level 1: Widest - name + years only
    results, hit_limit = oa_client.search_all(
        name=search_name,
        year_start=year_start,
        year_end=year_end,
    )
    if hit_limit or _count_docs(results) > TARGET_CANDIDATES:
        # Level 2: Add record_type
        results, hit_limit = oa_client.search_all(
            name=search_name,
            record_type=record_type,
            year_start=year_start,
            year_end=year_end,
        )

    if hit_limit or _count_docs(results) > TARGET_CANDIDATES:
        # Level 3: Add relation_type
        results, hit_limit = oa_client.search_all(
            name=search_name,
            record_type=record_type,
            relation_type=relation_type,
            year_start=year_start,
            year_end=year_end,
        )

    if (hit_limit or _count_docs(results) > TARGET_CANDIDATES) and known_places:
        # Level 4: Add place (first known place)
        results, _hit_limit = oa_client.search_all(
            name=search_name,
            record_type=record_type,
            relation_type=relation_type,
            eventplace=known_places[0],
            year_start=year_start,
            year_end=year_end,
        )

    return results


def search_candidates_for_slot(
    g: models.Graph,
    couple_id: str,
    slot: str,
    max_results: int = 10,
) -> list[Candidate]:
    """Search for candidate sources for a given slot.

    Uses narrowing query strategy: starts wide, narrows if too many results.
    Validates candidates using fuzzy name matching with CBG variants.

    Args:
        g: The graph containing known facts.
        couple_id: Format "father_id_mother_id".
        slot: One of birth_father, birth_mother, marriage, death_father, death_mother.
        max_results: Maximum number of candidates to return.

    Returns:
        List of Candidate objects, ranked by relevance (place match, then date proximity).
    """
    # Parse couple_id
    parts = couple_id.split("_", 1)
    if len(parts) != 2:
        return []
    father_id, mother_id = parts

    # Get slot configuration
    config = SLOT_CONFIG.get(slot)
    if not config:
        return []
    event_type, target_role, record_type, relation_type, is_father = config

    # Determine target person and sex
    target_id = father_id if is_father else mother_id
    spouse_id = mother_id if is_father else father_id
    expected_sex = models.Sex.MALE if is_father else models.Sex.FEMALE

    # Get person's names for search
    names = graph.person_names(g, target_id)
    if not names:
        return []

    # Get inferred year range
    couple_years = _build_couple_years(g, father_id, mother_id)
    inferred = year_inference.infer_years(couple_years)
    year_start, year_end = _get_year_range_for_slot(inferred, slot)

    # Get known places for ranking and narrowing
    known_places = graph.person_places(g, target_id)

    # Build validation context
    known_spouse_names = graph.person_names(g, spouse_id) if slot == "marriage" else []
    known_birth_years = graph.person_birth_years(g, target_id)

    # Get parent names for validation
    father_of_target = g.father_map.get(target_id)
    mother_of_target = g.mother_map.get(target_id)
    known_father_names = graph.person_names(g, father_of_target) if father_of_target else []
    known_mother_names = graph.person_names(g, mother_of_target) if mother_of_target else []

    # Get spouse's parent names for marriage validation
    known_spouse_father_names: list[models.Name] = []
    known_spouse_mother_names: list[models.Name] = []
    if slot == "marriage":
        spouse_father = g.father_map.get(spouse_id)
        spouse_mother = g.mother_map.get(spouse_id)
        if spouse_father:
            known_spouse_father_names = graph.person_names(g, spouse_father)
        if spouse_mother:
            known_spouse_mother_names = graph.person_names(g, spouse_mother)

    validation_ctx = ValidationContext(
        expected_event_type=event_type,
        expected_sex=expected_sex,
        target_role=target_role,
        known_names=names,
        known_birth_years=known_birth_years,
        known_spouse_names=known_spouse_names,
        known_father_names=known_father_names,
        known_mother_names=known_mother_names,
        known_spouse_father_names=known_spouse_father_names,
        known_spouse_mother_names=known_spouse_mother_names,
    )

    # Generate search name variants
    search_names = _get_search_names(names)

    # Search and validate
    candidates: list[Candidate] = []
    seen_source_ids: set[str] = set()

    for search_name in search_names:
        # Search with narrowing strategy
        results = _search_with_narrowing(
            search_name=search_name,
            record_type=record_type,
            relation_type=relation_type,
            year_start=year_start,
            year_end=year_end,
            known_places=known_places,
        )

        # Process search results
        for _url, data, _from_cache in results:
            if data is None:
                continue
            docs = data.get("response", {}).get("docs", [])

            for doc in docs:
                archive = doc.get("archive_code")
                identifier = doc.get("identifier")
                if not archive or not identifier:
                    continue

                source_id = f"{archive}:{identifier}"
                if source_id in seen_source_ids:
                    continue
                seen_source_ids.add(source_id)

                # Phase 1: Quick rejection from search result
                if _can_reject_from_search_result(doc, names, relation_type):
                    continue

                # Fetch full record
                show_url, record_data, _cached = oa_client.show(archive, identifier)
                if record_data is None:
                    continue

                # Parse to source
                source = oa_parsing.to_source(
                    archive=archive,
                    identifier=identifier,
                    url=show_url,
                    record=record_data,
                    expected_sex=expected_sex,
                )
                if source is None:
                    continue

                # Phase 2: Full validation
                if not _validate_source(source, validation_ctx):
                    continue

                # Build candidate with role_facts
                candidate = _build_candidate_from_source(source, archive, identifier)
                candidates.append(candidate)

        # Stop if we found candidates from this search name
        if candidates:
            break

    # Rank candidates by place match and date proximity
    candidates.sort(key=lambda c: _rank_candidate(c, known_places, year_start, year_end))

    # Return top results
    return candidates[:max_results]
