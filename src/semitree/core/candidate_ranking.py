from dataclasses import dataclass

from semitree.core import models, oa_client


@dataclass
class CandidateRoleFact:
    role: str
    fact_type: str
    value: str


@dataclass
class Candidate:
    source_id: str
    url: str
    event_type: str
    event_date: str | None
    event_place: str | None
    role_facts: list[CandidateRoleFact]


def format_date(date: models.Date | None) -> str | None:
    if date is None:
        return None
    parts = [str(date.year)]
    if date.month:
        parts.insert(0, f"{date.month:02d}")
    if date.day:
        parts.insert(0, f"{date.day:02d}")
    return "-".join(parts)


def _format_name(name: models.Name | None) -> str | None:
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


def _format_fact_value(fact: models.RoleFact) -> str:
    if isinstance(fact, models.NameFact):
        return _format_name(fact.value) or ""
    elif isinstance(fact, models.SexFact):
        return fact.value.value
    elif isinstance(fact, models.AgeYearsFact):
        return str(fact.value)
    elif isinstance(fact, models.ProfessionFact):
        return fact.value
    elif isinstance(fact, models.ResidenceFact):
        return fact.value
    elif isinstance(fact, (models.BirthFact, models.DeathFact, models.MarriageFact)):
        parts = []
        if fact.value.date:
            parts.append(format_date(fact.value.date) or "")
        if fact.value.place:
            parts.append(fact.value.place)
        return " ".join(parts)
    return str(fact.value)


def _places_match(place1: str, place2: str) -> bool:
    p1 = place1.lower().strip()
    p2 = place2.lower().strip()
    if p1 == p2:
        return True
    # One contains the other (e.g., "Maastricht" matches "Gemeente Maastricht")
    if p1 in p2 or p2 in p1:
        return True
    return False


def rank_candidate(
    candidate: Candidate,
    known_places: list[str],
    year_start: int | None,
    year_end: int | None,
) -> tuple[int, int]:
    # Place ranking: 0 if matches known place, 1 otherwise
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
            parts = candidate.event_date.split("-")
            event_year = int(parts[-1]) if len(parts[-1]) == 4 else int(parts[0])
            middle = (year_start + year_end) // 2
            date_proximity = abs(event_year - middle)
        except (ValueError, IndexError):
            pass

    return (place_rank, date_proximity)


def build_candidate_from_source(source: models.Source, archive: str, identifier: str) -> Candidate:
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
        event_date=format_date(source.event.date) if source.event else None,
        event_place=source.event.place if source.event else None,
        role_facts=role_facts,
    )
