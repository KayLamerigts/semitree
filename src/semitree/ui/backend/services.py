"""Services for the UI backend - bridge between routes and core module."""

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

from semitree.core import models, graph, storage, oa_client, oa_parsing
from semitree.core import year_inference, cbg_client, candidate_search
from semitree.ui.backend.schemas import SourceStatus, SourceInfo, CoupleListItem, CoupleDetail, PersonContext, SearchContext, RoleFactData, InferredYears, YearRange, AdditionalSearchInfo, CandidateResponse, CandidateRoleFactResponse

# Global graph instance (loaded at startup)
_graph: models.Graph | None = None
_sources_path: Path | None = None


def init_graph(sources_path: Path) -> None:
    """Initialize the graph from source files."""
    global _graph, _sources_path
    _sources_path = sources_path
    sources = storage.load(sources_path) if sources_path.exists() else []
    _graph = graph.create_graph(sources)


def get_graph() -> models.Graph:
    """Get the current graph, initializing if needed."""
    global _graph
    if _graph is None:
        raise RuntimeError("Graph not initialized. Call init_graph first.")
    return _graph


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


def _format_fact_value(fact: models.RoleFact) -> str:
    """Format a fact value for display."""
    if isinstance(fact, models.NameFact):
        name = fact.value
        parts = [name.first]
        if name.second:
            parts.append(name.second)
        if name.prefix:
            parts.append(name.prefix)
        parts.append(name.last)
        return " ".join(parts)
    elif isinstance(fact, models.SexFact):
        return fact.value.value  # "male" or "female"
    elif isinstance(fact, models.BirthFact):
        date_str = _format_date(fact.value.date) or ""
        place_str = fact.value.place or ""
        return f"{date_str} {place_str}".strip() or "—"
    elif isinstance(fact, models.DeathFact):
        date_str = _format_date(fact.value.date) or ""
        place_str = fact.value.place or ""
        return f"{date_str} {place_str}".strip() or "—"
    elif isinstance(fact, models.MarriageFact):
        date_str = _format_date(fact.value.date) or ""
        place_str = fact.value.place or ""
        return f"{date_str} {place_str}".strip() or "—"
    elif isinstance(fact, models.AgeYearsFact):
        return f"{fact.value} years"
    elif isinstance(fact, models.ProfessionFact):
        return fact.value
    elif isinstance(fact, models.ResidenceFact):
        return fact.value
    else:
        return str(fact.value)


def _get_role_facts(source: models.Source) -> list[RoleFactData]:
    """Extract and format all role facts from a source."""
    facts = []
    for fact in source.role_facts:
        facts.append(RoleFactData(
            role=fact.role.value,
            fact_type=fact.fact_type,
            value=_format_fact_value(fact),
        ))
    return facts


def _get_source_metadata_json(source: models.Source) -> str | None:
    """Extract metadata from a source as formatted JSON string."""
    if not source.metadata:
        return None
    # Filter out None values and format nicely
    filtered = {k: v for k, v in source.metadata.items() if v is not None}
    if not filtered:
        return None
    return json.dumps(filtered, indent=2, ensure_ascii=False)


def _source_to_info(source: models.Source) -> SourceInfo:
    """Convert a Source to a SourceInfo for display."""
    url = source.urls.get("openarchieven") if source.urls else None
    event_type_str = source.event_type.value if source.event_type else None
    return SourceInfo(
        source_id=source.source_id,
        event_type=event_type_str,
        event_date=_format_date(source.event.date) if source.event else None,
        event_place=source.event.place if source.event else None,
        url=url,
        role_facts=_get_role_facts(source),
        metadata_json=_get_source_metadata_json(source),
    )


def _sources_to_status(sources: list[models.Source]) -> SourceStatus:
    """Convert a list of Sources to a SourceStatus."""
    if not sources:
        return SourceStatus(has_source=False)

    infos = [_source_to_info(s) for s in sources]
    first = infos[0]
    return SourceStatus(
        has_source=True,
        sources=infos,
        # Legacy fields from first source
        source_id=first.source_id,
        event_type=first.event_type,
        event_date=first.event_date,
        event_place=first.event_place,
        url=first.url,
        role_facts=first.role_facts,
        metadata_json=first.metadata_json,
    )


def _get_person_event_sources(
    g: models.Graph,
    person_id: str,
    event_type: models.EventType,
    role: models.Role,
) -> list[models.Source]:
    """Get all sources where person has the specified role in the event type."""
    sources = []
    for source in g.source_map.get(person_id, []):
        if source.event_type != event_type:
            continue
        if source.role_map.get(role) == person_id:
            sources.append(source)
    return sources


def _get_couple_marriage_sources(
    g: models.Graph, husband_id: str, wife_id: str
) -> list[models.Source]:
    """Get all marriage sources for a couple."""
    sources = []
    for source in g.source_map.get(husband_id, []):
        if source.event_type != models.EventType.MARRIAGE:
            continue
        if (
            source.role_map.get(models.Role.HUSBAND) == husband_id
            and source.role_map.get(models.Role.WIFE) == wife_id
        ):
            sources.append(source)
    return sources


def _get_person_birth_source(g: models.Graph, person_id: str) -> SourceStatus:
    """Get birth source status for a person."""
    sources = _get_person_event_sources(
        g, person_id, models.EventType.BIRTH, models.Role.CHILD
    )
    return _sources_to_status(sources)


def _get_person_death_source(g: models.Graph, person_id: str) -> SourceStatus:
    """Get death source status for a person."""
    sources = _get_person_event_sources(
        g, person_id, models.EventType.DEATH, models.Role.DECEASED
    )
    return _sources_to_status(sources)


def _get_couple_marriage_source(
    g: models.Graph, father_id: str, mother_id: str
) -> SourceStatus:
    """Get marriage source status for a couple."""
    sources = _get_couple_marriage_sources(g, father_id, mother_id)
    return _sources_to_status(sources)


def _get_person_display_name(g: models.Graph, person_id: str) -> str:
    """Get display name for a person."""
    names = graph.person_names(g, person_id)
    if names:
        return str(names[0])
    return person_id


def _build_person_context(g: models.Graph, person_id: str) -> PersonContext:
    """Build a PersonContext from all known facts about a person.

    Uses core graph functions which correctly filter facts by role.
    """
    names = [str(n) for n in graph.person_names(g, person_id)]
    return PersonContext(
        names=names,
        birth_years=graph.person_birth_years(g, person_id),
        birth_places=graph.person_birth_places(g, person_id),
        death_years=graph.person_death_years(g, person_id),
        death_places=graph.person_death_places(g, person_id),
        marriage_years=graph.person_marriage_years(g, person_id),
        marriage_places=graph.person_marriage_places(g, person_id),
        places=graph.person_places(g, person_id),
    )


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
    child_id = graph.get_person_child(g, husband_id)
    if child_id:
        ctx.child = _build_person_years(g, child_id)

    # Get husband's parents
    husband_father, husband_mother = graph.get_person_parents(g, husband_id)
    if husband_father:
        ctx.husband_father = _build_person_years(g, husband_father)
    if husband_mother:
        ctx.husband_mother = _build_person_years(g, husband_mother)

    # Get wife's parents
    wife_father, wife_mother = graph.get_person_parents(g, wife_id)
    if wife_father:
        ctx.wife_father = _build_person_years(g, wife_father)
    if wife_mother:
        ctx.wife_mother = _build_person_years(g, wife_mother)

    return ctx


def _build_inferred_years(g: models.Graph, husband_id: str, wife_id: str) -> InferredYears:
    """Build InferredYears from the graph."""
    couple_years = _build_couple_years(g, husband_id, wife_id)
    inferred = year_inference.infer_years(couple_years)
    return InferredYears(
        birth_husband=YearRange(start=inferred.birth_husband[0], end=inferred.birth_husband[1]),
        birth_wife=YearRange(start=inferred.birth_wife[0], end=inferred.birth_wife[1]),
        death_husband=YearRange(start=inferred.death_husband[0], end=inferred.death_husband[1]),
        death_wife=YearRange(start=inferred.death_wife[0], end=inferred.death_wife[1]),
        marriage=YearRange(start=inferred.marriage[0], end=inferred.marriage[1]),
    )


def _get_additional_search_info(g: models.Graph, husband_id: str, wife_id: str) -> AdditionalSearchInfo:
    """Get additional search info (name variants) for a couple."""
    husband_names = graph.person_names(g, husband_id)
    wife_names = graph.person_names(g, wife_id)

    husband_lastnames: set[str] = set()
    for name in husband_names:
        husband_lastnames.update(cbg_client.get_alternative_lastnames(name.last))

    wife_lastnames: set[str] = set()
    for name in wife_names:
        wife_lastnames.update(cbg_client.get_alternative_lastnames(name.last))

    return AdditionalSearchInfo(
        husband_alternative_lastnames=sorted(husband_lastnames),
        wife_alternative_lastnames=sorted(wife_lastnames),
    )


def _build_search_context(
    g: models.Graph,
    husband_id: str,
    wife_id: str,
) -> SearchContext:
    """Build a SearchContext for a couple."""
    ctx = SearchContext(
        husband=_build_person_context(g, husband_id),
        wife=_build_person_context(g, wife_id),
    )

    # Get child (use husband's child, should be same as wife's)
    child_id = graph.get_person_child(g, husband_id)
    if child_id:
        ctx.child = _build_person_context(g, child_id)

    # Get husband's parents
    husband_father, husband_mother = graph.get_person_parents(g, husband_id)
    if husband_father:
        ctx.husband_father = _build_person_context(g, husband_father)
    if husband_mother:
        ctx.husband_mother = _build_person_context(g, husband_mother)

    # Get wife's parents
    wife_father, wife_mother = graph.get_person_parents(g, wife_id)
    if wife_father:
        ctx.wife_father = _build_person_context(g, wife_father)
    if wife_mother:
        ctx.wife_mother = _build_person_context(g, wife_mother)

    return ctx


def list_couples() -> list[CoupleListItem]:
    """List all couples in the graph, ordered by generation and tree position.

    Starts from init:self and does BFS to find all ancestor couples.
    Generation 0 = parents (1 couple)
    Generation 1 = grandparents (2 couples)
    Generation 2 = great-grandparents (4 couples)
    etc.

    Within each generation, father's side comes before mother's side.
    """
    g = get_graph()

    result: list[CoupleListItem] = []

    # Start from init:self's parents
    father_id = g.father_map.get("init:self")
    mother_id = g.mother_map.get("init:self")

    if not father_id or not mother_id:
        return result

    # BFS queue: (father_id, mother_id, generation, position)
    queue: list[tuple[str, str, int, int]] = [(father_id, mother_id, 0, 0)]
    seen: set[tuple[str, str]] = set()

    while queue:
        father_id, mother_id, generation, position = queue.pop(0)

        # Skip if already processed
        couple_key = (father_id, mother_id)
        if couple_key in seen:
            continue
        seen.add(couple_key)

        # Get source status for this couple
        birth_father = _get_person_birth_source(g, father_id)
        birth_mother = _get_person_birth_source(g, mother_id)
        marriage = _get_couple_marriage_source(g, father_id, mother_id)
        death_father = _get_person_death_source(g, father_id)
        death_mother = _get_person_death_source(g, mother_id)

        completion = sum([
            birth_father.has_source,
            birth_mother.has_source,
            marriage.has_source,
            death_father.has_source,
            death_mother.has_source,
        ])

        # Get birth years from any source (BirthFact), not just birth sources
        father_birth_years = graph.person_birth_years(g, father_id)
        mother_birth_years = graph.person_birth_years(g, mother_id)

        result.append(CoupleListItem(
            couple_id=f"{father_id}_{mother_id}",
            father_name=_get_person_display_name(g, father_id),
            mother_name=_get_person_display_name(g, mother_id),
            birth_father=birth_father,
            birth_mother=birth_mother,
            marriage=marriage,
            death_father=death_father,
            death_mother=death_mother,
            completion=completion,
            generation=generation,
            position=position,
            birth_year_father=father_birth_years[0] if father_birth_years else None,
            birth_year_mother=mother_birth_years[0] if mother_birth_years else None,
        ))

        # Add parents of this couple to queue (next generation)
        # Father's parents get position 2*position, mother's parents get 2*position+1
        next_gen = generation + 1

        # Father's parents
        ff = g.father_map.get(father_id)
        fm = g.mother_map.get(father_id)
        if ff and fm:
            queue.append((ff, fm, next_gen, 2 * position))

        # Mother's parents
        mf = g.father_map.get(mother_id)
        mm = g.mother_map.get(mother_id)
        if mf and mm:
            queue.append((mf, mm, next_gen, 2 * position + 1))

    # Sort by generation, then position
    result.sort(key=lambda c: (c.generation, c.position))
    return result


def get_couple(couple_id: str) -> CoupleDetail | None:
    """Get detailed view of a couple."""
    parts = couple_id.split("_", 1)
    if len(parts) != 2:
        return None

    father_id, mother_id = parts
    g = get_graph()

    # Verify these are actually a couple
    if g.spouse_map.get(father_id) != mother_id:
        return None

    return CoupleDetail(
        couple_id=couple_id,
        father_id=father_id,
        mother_id=mother_id,
        father_name=_get_person_display_name(g, father_id),
        mother_name=_get_person_display_name(g, mother_id),
        birth_father=_get_person_birth_source(g, father_id),
        birth_mother=_get_person_birth_source(g, mother_id),
        marriage=_get_couple_marriage_source(g, father_id, mother_id),
        death_father=_get_person_death_source(g, father_id),
        death_mother=_get_person_death_source(g, mother_id),
        search_context=_build_search_context(g, father_id, mother_id),
        inferred_years=_build_inferred_years(g, father_id, mother_id),
        additional_search_info=_get_additional_search_info(g, father_id, mother_id),
    )


def add_source_by_url(url: str, couple_id: str, slot: str) -> tuple[bool, str, str | None]:
    """Add a source by OpenArchieven URL.

    Returns (success, message, source_id).
    """
    import time
    start = time.time()
    global _graph

    try:
        # Parse URL to get archive and identifier
        archive, identifier = oa_client.parse_record_url(url)
    except ValueError as e:
        return False, str(e), None

    # Check for duplicate URL
    g = get_graph()
    oa_url = oa_client.build_record_url(archive, identifier)
    if graph.url_exists(g, oa_url):
        return False, "This source URL is already in the tree", None

    # Fetch from API
    logger.info(f"add_source: fetching record ({time.time() - start:.2f}s)")
    raw_result, response_data, cached = oa_client.show(archive, identifier)
    logger.info(f"add_source: fetched (cached={cached}) ({time.time() - start:.2f}s)")
    if response_data is None:
        return False, f"Failed to fetch record from OpenArchieven: {raw_result}", None

    # Parse parts of couple_id
    parts = couple_id.split("_", 1)
    if len(parts) != 2:
        return False, "Invalid couple_id format", None
    father_id, mother_id = parts

    # Determine expected_sex and target role based on slot
    slot_config: dict[str, tuple[models.Sex, models.Role, str]] = {
        "birth_father": (models.Sex.MALE, models.Role.CHILD, father_id),
        "birth_mother": (models.Sex.FEMALE, models.Role.CHILD, mother_id),
        "death_father": (models.Sex.MALE, models.Role.DECEASED, father_id),
        "death_mother": (models.Sex.FEMALE, models.Role.DECEASED, mother_id),
        "marriage": (models.Sex.MALE, models.Role.HUSBAND, father_id),
    }

    if slot not in slot_config:
        return False, f"Unknown slot: {slot}", None

    expected_sex, target_role, person_id = slot_config[slot]

    # Parse the response using oa_parsing.to_source
    api_url = f"https://api.openarchieven.nl/1.1/records/show.json?archive={archive}&identifier={identifier}"
    try:
        source = oa_parsing.to_source(
            archive=archive,
            identifier=identifier,
            url=api_url,
            record=response_data,
            expected_sex=expected_sex,
        )
        if source is None:
            return False, "Failed to parse source: unknown record type", None
    except Exception as e:
        return False, f"Failed to parse source: {e}", None

    # Remap local IDs to graph IDs using the core function
    logger.info(f"add_source: remapping IDs ({time.time() - start:.2f}s)")
    source = graph.remap_role_ids(source, person_id, target_role, g)

    # Save to JSON
    logger.info(f"add_source: saving to disk ({time.time() - start:.2f}s)")
    if _sources_path is not None:
        storage.write_source(_sources_path, source)

    # Update in-memory graph
    logger.info(f"add_source: updating graph ({time.time() - start:.2f}s)")
    try:
        graph.add_source(g, source)
    except ValueError as e:
        return False, f"Source conflicts with existing data: {e}", None

    logger.info(f"add_source: done ({time.time() - start:.2f}s)")
    return True, "Source added successfully", source.source_id


def search_candidates(couple_id: str, slot: str) -> list[CandidateResponse]:
    """Search for candidate sources for a slot.

    Thin wrapper around core.candidate_search.
    """
    g = get_graph()
    candidates = candidate_search.search_candidates_for_slot(g, couple_id, slot)
    return [
        CandidateResponse(
            source_id=c.source_id,
            url=c.url,
            event_type=c.event_type,
            event_date=c.event_date,
            event_place=c.event_place,
            role_facts=[
                CandidateRoleFactResponse(
                    role=rf.role,
                    fact_type=rf.fact_type,
                    value=rf.value,
                )
                for rf in c.role_facts
            ],
        )
        for c in candidates
    ]


