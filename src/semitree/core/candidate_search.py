from semitree.core import models, graph_ops, oa_client, oa_parsing, year_inference, cbg_client
from semitree.core.candidate_validation import ValidationContext, validate_source, can_reject_from_search_result
from semitree.core.candidate_ranking import Candidate, CandidateRoleFact, rank_candidate, build_candidate_from_source


SLOT_CONFIG: dict[str, tuple[models.EventType, models.Role, str, str, bool]] = {
    "birth_father": (models.EventType.BIRTH, models.Role.CHILD, "BS Geboorte", "Kind", True),
    "birth_mother": (models.EventType.BIRTH, models.Role.CHILD, "BS Geboorte", "Kind", False),
    "death_father": (models.EventType.DEATH, models.Role.DECEASED, "BS Overlijden", "Overledene", True),
    "death_mother": (models.EventType.DEATH, models.Role.DECEASED, "BS Overlijden", "Overledene", False),
    "marriage": (models.EventType.MARRIAGE, models.Role.HUSBAND, "BS Huwelijk", "Bruidegom", True),
}

TARGET_CANDIDATES = 10


def _get_year_range_for_slot(
    inferred: year_inference.InferredYears, slot: str
) -> tuple[int | None, int | None]:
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


def _get_search_names(known_names: list[models.Name]) -> list[str]:
    search_names: list[str] = []
    seen_lastnames: set[str] = set()

    for name in known_names:
        full_name = f"{name.first} {name.last}"
        if full_name not in search_names:
            search_names.append(full_name)

        if name.last and name.last.lower() not in seen_lastnames:
            seen_lastnames.add(name.last.lower())
            search_names.append(name.last)
            for alt in cbg_client.get_alternative_lastnames(name.last):
                if alt.lower() not in seen_lastnames:
                    seen_lastnames.add(alt.lower())
                    search_names.append(alt)

    return search_names


def _count_docs(results: list[tuple[str, dict, bool]]) -> int:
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
    # Level 1: name + years only
    results, hit_limit = oa_client.search_all(
        name=search_name,
        year_start=year_start,
        year_end=year_end,
    )
    if hit_limit or _count_docs(results) > TARGET_CANDIDATES:
        # Level 2: + record_type
        results, hit_limit = oa_client.search_all(
            name=search_name,
            record_type=record_type,
            year_start=year_start,
            year_end=year_end,
        )

    if hit_limit or _count_docs(results) > TARGET_CANDIDATES:
        # Level 3: + relation_type
        results, hit_limit = oa_client.search_all(
            name=search_name,
            record_type=record_type,
            relation_type=relation_type,
            year_start=year_start,
            year_end=year_end,
        )

    if (hit_limit or _count_docs(results) > TARGET_CANDIDATES) and known_places:
        # Level 4: + place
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
    graph: models.Graph,
    couple_id: str,
    slot: str,
    max_results: int = 10,
) -> list[Candidate]:
    parts = couple_id.split("_", 1)
    if len(parts) != 2:
        return []
    father_id, mother_id = parts

    config = SLOT_CONFIG.get(slot)
    if not config:
        return []
    event_type, target_role, record_type, relation_type, is_father = config

    target_id = father_id if is_father else mother_id
    spouse_id = mother_id if is_father else father_id
    expected_sex = models.Sex.MALE if is_father else models.Sex.FEMALE

    names = graph_ops.person_names(graph, target_id)
    if not names:
        return []

    inferred = year_inference.infer_couple_years(graph, father_id, mother_id)
    year_start, year_end = _get_year_range_for_slot(inferred, slot)

    known_places = graph_ops.person_places(graph, target_id)

    known_spouse_names = graph_ops.person_names(graph, spouse_id) if slot == "marriage" else []
    known_birth_years = graph_ops.person_birth_years(graph, target_id)

    father_of_target = graph.father_map.get(target_id)
    mother_of_target = graph.mother_map.get(target_id)
    known_father_names = graph_ops.person_names(graph, father_of_target) if father_of_target else []
    known_mother_names = graph_ops.person_names(graph, mother_of_target) if mother_of_target else []

    known_spouse_father_names: list[models.Name] = []
    known_spouse_mother_names: list[models.Name] = []
    if slot == "marriage":
        spouse_father = graph.father_map.get(spouse_id)
        spouse_mother = graph.mother_map.get(spouse_id)
        if spouse_father:
            known_spouse_father_names = graph_ops.person_names(graph, spouse_father)
        if spouse_mother:
            known_spouse_mother_names = graph_ops.person_names(graph, spouse_mother)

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

    search_names = _get_search_names(names)

    candidates: list[Candidate] = []
    seen_source_ids: set[str] = set()

    for search_name in search_names:
        results = _search_with_narrowing(
            search_name=search_name,
            record_type=record_type,
            relation_type=relation_type,
            year_start=year_start,
            year_end=year_end,
            known_places=known_places,
        )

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

                if can_reject_from_search_result(doc, names, relation_type):
                    continue

                show_url, record_data, _cached = oa_client.show(archive, identifier)
                if record_data is None:
                    continue

                source = oa_parsing.to_source(
                    archive=archive,
                    identifier=identifier,
                    url=show_url,
                    record=record_data,
                    expected_sex=expected_sex,
                )
                if source is None:
                    continue

                if not validate_source(source, validation_ctx):
                    continue

                candidate = build_candidate_from_source(source, archive, identifier)
                candidates.append(candidate)

        if candidates:
            break

    candidates.sort(key=lambda c: rank_candidate(c, known_places, year_start, year_end))

    return candidates[:max_results]
