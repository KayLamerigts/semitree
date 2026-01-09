import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

from semitree.core import models, graph_ops, storage, oa_client, oa_parsing, candidate_search
from semitree.core import year_inference, cbg_client
from semitree.ui.backend.schemas import SourceStatus, SourceInfo, CoupleListItem, CoupleDetail, PersonContext, SearchContext, RoleFactData, InferredYears, YearRange, AdditionalSearchInfo, CandidateResponse, CandidateRoleFactResponse


@dataclass
class GraphService:
    """Service that holds the family graph and sources path."""
    graph: models.Graph
    sources_path: Path


# Module-level service instance for FastAPI dependency injection
_service: GraphService | None = None


def init_service(sources_path: Path) -> None:
    """Initialize the graph service. Called during app startup."""
    global _service
    sources = storage.load(sources_path) if sources_path.exists() else []
    graph = graph_ops.create_graph(sources)
    _service = GraphService(graph=graph, sources_path=sources_path)


def get_service() -> GraphService:
    """Get the graph service. Use as FastAPI dependency."""
    if _service is None:
        raise RuntimeError("GraphService not initialized. Call init_service first.")
    return _service


def _format_date(date: models.Date | None) -> str | None:
    if date is None:
        return None
    parts = [str(date.year)]
    if date.month:
        parts.insert(0, f"{date.month:02d}")
    if date.day:
        parts.insert(0, f"{date.day:02d}")
    return "-".join(parts)


def _format_fact_value(fact: models.RoleFact) -> str:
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
        return fact.value.value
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
    facts = []
    for fact in source.role_facts:
        facts.append(RoleFactData(
            role=fact.role.value,
            fact_type=fact.fact_type,
            value=_format_fact_value(fact),
        ))
    return facts


def _get_source_metadata_json(source: models.Source) -> str | None:
    if not source.metadata:
        return None
    filtered = {k: v for k, v in source.metadata.items() if v is not None}
    if not filtered:
        return None
    return json.dumps(filtered, indent=2, ensure_ascii=False)


def _source_to_info(source: models.Source) -> SourceInfo:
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
    if not sources:
        return SourceStatus(has_source=False)

    infos = [_source_to_info(s) for s in sources]
    first = infos[0]
    return SourceStatus(
        has_source=True,
        sources=infos,
        # Legacy fields from first source for backwards compatibility
        source_id=first.source_id,
        event_type=first.event_type,
        event_date=first.event_date,
        event_place=first.event_place,
        url=first.url,
        role_facts=first.role_facts,
        metadata_json=first.metadata_json,
    )


def _get_person_event_sources(
    graph: models.Graph,
    person_id: str,
    event_type: models.EventType,
    role: models.Role,
) -> list[models.Source]:
    sources = []
    for source in graph.source_map.get(person_id, []):
        if source.event_type != event_type:
            continue
        if source.role_map.get(role) == person_id:
            sources.append(source)
    return sources


def _get_couple_marriage_sources(
    graph: models.Graph, husband_id: str, wife_id: str
) -> list[models.Source]:
    sources = []
    for source in graph.source_map.get(husband_id, []):
        if source.event_type != models.EventType.MARRIAGE:
            continue
        if (
            source.role_map.get(models.Role.HUSBAND) == husband_id
            and source.role_map.get(models.Role.WIFE) == wife_id
        ):
            sources.append(source)
    return sources


def _get_person_birth_source(graph: models.Graph, person_id: str) -> SourceStatus:
    sources = _get_person_event_sources(
        graph, person_id, models.EventType.BIRTH, models.Role.CHILD
    )
    return _sources_to_status(sources)


def _get_person_death_source(graph: models.Graph, person_id: str) -> SourceStatus:
    sources = _get_person_event_sources(
        graph, person_id, models.EventType.DEATH, models.Role.DECEASED
    )
    return _sources_to_status(sources)


def _get_couple_marriage_source(
    graph: models.Graph, father_id: str, mother_id: str
) -> SourceStatus:
    sources = _get_couple_marriage_sources(graph, father_id, mother_id)
    return _sources_to_status(sources)


def _get_person_display_name(graph: models.Graph, person_id: str) -> str:
    names = graph_ops.person_names(graph, person_id)
    if names:
        return str(names[0])
    return person_id


def _build_person_context(graph: models.Graph, person_id: str) -> PersonContext:
    names = [str(n) for n in graph_ops.person_names(graph, person_id)]
    return PersonContext(
        names=names,
        birth_years=graph_ops.person_birth_years(graph, person_id),
        birth_places=graph_ops.person_birth_places(graph, person_id),
        death_years=graph_ops.person_death_years(graph, person_id),
        death_places=graph_ops.person_death_places(graph, person_id),
        marriage_years=graph_ops.person_marriage_years(graph, person_id),
        marriage_places=graph_ops.person_marriage_places(graph, person_id),
        places=graph_ops.person_places(graph, person_id),
    )


def _build_inferred_years(graph: models.Graph, husband_id: str, wife_id: str) -> InferredYears:
    inferred = year_inference.infer_couple_years(graph, husband_id, wife_id)
    return InferredYears(
        birth_husband=YearRange(start=inferred.birth_husband[0], end=inferred.birth_husband[1]),
        birth_wife=YearRange(start=inferred.birth_wife[0], end=inferred.birth_wife[1]),
        death_husband=YearRange(start=inferred.death_husband[0], end=inferred.death_husband[1]),
        death_wife=YearRange(start=inferred.death_wife[0], end=inferred.death_wife[1]),
        marriage=YearRange(start=inferred.marriage[0], end=inferred.marriage[1]),
    )


def _get_additional_search_info(graph: models.Graph, husband_id: str, wife_id: str) -> AdditionalSearchInfo:
    husband_names = graph_ops.person_names(graph, husband_id)
    wife_names = graph_ops.person_names(graph, wife_id)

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
    graph: models.Graph,
    husband_id: str,
    wife_id: str,
) -> SearchContext:
    ctx = SearchContext(
        husband=_build_person_context(graph, husband_id),
        wife=_build_person_context(graph, wife_id),
    )

    child_id = graph_ops.get_person_child(graph, husband_id)
    if child_id:
        ctx.child = _build_person_context(graph, child_id)

    husband_father, husband_mother = graph_ops.get_person_parents(graph, husband_id)
    if husband_father:
        ctx.husband_father = _build_person_context(graph, husband_father)
    if husband_mother:
        ctx.husband_mother = _build_person_context(graph, husband_mother)

    wife_father, wife_mother = graph_ops.get_person_parents(graph, wife_id)
    if wife_father:
        ctx.wife_father = _build_person_context(graph, wife_father)
    if wife_mother:
        ctx.wife_mother = _build_person_context(graph, wife_mother)

    return ctx


def list_couples(svc: GraphService) -> list[CoupleListItem]:
    """List all ancestor couples via BFS from init:self."""
    graph = svc.graph

    result: list[CoupleListItem] = []

    father_id = graph.father_map.get("init:self")
    mother_id = graph.mother_map.get("init:self")

    if not father_id or not mother_id:
        return result

    queue: list[tuple[str, str, int, int]] = [(father_id, mother_id, 0, 0)]
    seen: set[tuple[str, str]] = set()

    while queue:
        father_id, mother_id, generation, position = queue.pop(0)

        couple_key = (father_id, mother_id)
        if couple_key in seen:
            continue
        seen.add(couple_key)

        birth_father = _get_person_birth_source(graph, father_id)
        birth_mother = _get_person_birth_source(graph, mother_id)
        marriage = _get_couple_marriage_source(graph, father_id, mother_id)
        death_father = _get_person_death_source(graph, father_id)
        death_mother = _get_person_death_source(graph, mother_id)

        completion = sum([
            birth_father.has_source,
            birth_mother.has_source,
            marriage.has_source,
            death_father.has_source,
            death_mother.has_source,
        ])

        father_birth_years = graph_ops.person_birth_years(graph, father_id)
        mother_birth_years = graph_ops.person_birth_years(graph, mother_id)

        result.append(CoupleListItem(
            couple_id=f"{father_id}_{mother_id}",
            father_name=_get_person_display_name(graph, father_id),
            mother_name=_get_person_display_name(graph, mother_id),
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

        next_gen = generation + 1

        ff = graph.father_map.get(father_id)
        fm = graph.mother_map.get(father_id)
        if ff and fm:
            queue.append((ff, fm, next_gen, 2 * position))

        mf = graph.father_map.get(mother_id)
        mm = graph.mother_map.get(mother_id)
        if mf and mm:
            queue.append((mf, mm, next_gen, 2 * position + 1))

    result.sort(key=lambda c: (c.generation, c.position))
    return result


def get_couple(svc: GraphService, couple_id: str) -> CoupleDetail | None:
    """Get detailed info for a specific couple."""
    parts = couple_id.split("_", 1)
    if len(parts) != 2:
        return None

    father_id, mother_id = parts
    graph = svc.graph

    if graph.spouse_map.get(father_id) != mother_id:
        return None

    return CoupleDetail(
        couple_id=couple_id,
        father_id=father_id,
        mother_id=mother_id,
        father_name=_get_person_display_name(graph, father_id),
        mother_name=_get_person_display_name(graph, mother_id),
        birth_father=_get_person_birth_source(graph, father_id),
        birth_mother=_get_person_birth_source(graph, mother_id),
        marriage=_get_couple_marriage_source(graph, father_id, mother_id),
        death_father=_get_person_death_source(graph, father_id),
        death_mother=_get_person_death_source(graph, mother_id),
        search_context=_build_search_context(graph, father_id, mother_id),
        inferred_years=_build_inferred_years(graph, father_id, mother_id),
        additional_search_info=_get_additional_search_info(graph, father_id, mother_id),
    )


def add_source_by_url(svc: GraphService, url: str, couple_id: str, slot: str) -> tuple[bool, str, str | None]:
    """Add a source by fetching from OpenArchieven URL."""
    start = time.time()
    graph = svc.graph

    try:
        archive, identifier = oa_client.parse_record_url(url)
    except ValueError as e:
        return False, str(e), None

    oa_url = oa_client.build_record_url(archive, identifier)
    if graph_ops.url_exists(graph, oa_url):
        return False, "This source URL is already in the tree", None

    logger.info(f"add_source: fetching record ({time.time() - start:.2f}s)")
    raw_result, response_data, cached = oa_client.show(archive, identifier)
    logger.info(f"add_source: fetched (cached={cached}) ({time.time() - start:.2f}s)")
    if response_data is None:
        return False, f"Failed to fetch record from OpenArchieven: {raw_result}", None

    parts = couple_id.split("_", 1)
    if len(parts) != 2:
        return False, "Invalid couple_id format", None
    father_id, mother_id = parts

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

    logger.info(f"add_source: remapping IDs ({time.time() - start:.2f}s)")
    source = graph_ops.remap_role_ids(source, person_id, target_role, graph)

    logger.info(f"add_source: saving to disk ({time.time() - start:.2f}s)")
    storage.write_source(svc.sources_path, source)

    logger.info(f"add_source: updating graph ({time.time() - start:.2f}s)")
    try:
        graph_ops.add_source(graph, source)
    except ValueError as e:
        return False, f"Source conflicts with existing data: {e}", None

    logger.info(f"add_source: done ({time.time() - start:.2f}s)")
    return True, "Source added successfully", source.source_id


def search_candidates(svc: GraphService, couple_id: str, slot: str) -> list[CandidateResponse]:
    """Search for candidate sources for a slot."""
    candidates = candidate_search.search_candidates_for_slot(svc.graph, couple_id, slot)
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
