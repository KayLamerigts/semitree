import time
from dataclasses import dataclass, field
from pathlib import Path

from kaytree.engine import debug_trace
from kaytree.engine.fuzzy_name_matching import exact_name_match, samish_name
from kaytree.engine.searching_year_inference import infer_year_range
from kaytree.graph import models as graph_models
from kaytree.graph import querying as graph_querying
from kaytree.oa import api as oa_api
from kaytree.oa import parsing as oa_parsing

# Module-level tracking for unknown types: list of (url, type_string) tuples
unknown_types: list[tuple[str, str]] = []

# Keys for aggregating query counts
_COUNT_KEYS = ["records", "rejected_search", "fetched", "rejected_validate", "accepted", "api_hits", "api_misses"]


def _format_search_stats(totals: dict, elapsed: float, result_str: str) -> str:
  """Format search statistics for output."""
  q, r, f = totals["queries"], totals["records"], totals["fetched"]
  rejected = totals["rejected_search"] + totals["rejected_validate"]
  disk_total = totals["api_hits"] + totals["api_misses"]
  disk_pct = (100 * totals["api_hits"] // disk_total) if disk_total > 0 else 0
  return f"      → {q}q {r}r ({rejected} rej, {f} fetch, {disk_pct}% disk) → {result_str} [{elapsed:.1f}s]"


@dataclass
class PersonSearchContext:
  """Known facts about a single person for search/validation."""

  names: list[graph_models.Name] = field(default_factory=list)
  birth_dates: list[graph_models.Date] = field(default_factory=list)
  death_dates: list[graph_models.Date] = field(default_factory=list)
  marriage_dates: list[graph_models.Date] = field(default_factory=list)
  datestamped_ages: list[tuple[int, graph_models.Date]] = field(default_factory=list)
  places: list[str] = field(default_factory=list)

  @property
  def birth_years(self) -> list[int]:
    return sorted({d.year for d in self.birth_dates})

  @property
  def death_years(self) -> list[int]:
    return sorted({d.year for d in self.death_dates})

  @property
  def marriage_years(self) -> list[int]:
    return sorted({d.year for d in self.marriage_dates})


@dataclass
class SearchContext:
  """Full context for searching a person's records."""

  target_event: graph_models.EventType
  target_role: graph_models.Role

  target: PersonSearchContext
  father: PersonSearchContext | None = None
  mother: PersonSearchContext | None = None
  spouse: PersonSearchContext | None = None
  spouse_father: PersonSearchContext | None = None
  spouse_mother: PersonSearchContext | None = None
  child: PersonSearchContext | None = None


def create_person_context(graph: graph_models.Graph, person_id: str) -> PersonSearchContext:
  """Build a PersonSearchContext from all known facts about a person."""
  return PersonSearchContext(
    names=graph_querying.person_names(graph, person_id),
    birth_dates=graph_querying.person_birth_dates(graph, person_id),
    death_dates=graph_querying.person_death_dates(graph, person_id),
    marriage_dates=graph_querying.person_marriage_dates(graph, person_id),
    datestamped_ages=graph_querying.person_datestamped_ages(graph, person_id),
    places=graph_querying.person_places(graph, person_id),
  )


def create_context(
  graph: graph_models.Graph,
  person_id: str,
  event_type: graph_models.EventType,
  role: graph_models.Role,
) -> SearchContext:
  """Build a SearchContext from all known facts about a person."""
  ctx = SearchContext(
    target_event=event_type,
    target_role=role,
    target=create_person_context(graph, person_id),
  )

  if father_id := graph.father_map.get(person_id):
    ctx.father = create_person_context(graph, father_id)

  if mother_id := graph.mother_map.get(person_id):
    ctx.mother = create_person_context(graph, mother_id)

  if spouse_id := graph.spouse_map.get(person_id):
    ctx.spouse = create_person_context(graph, spouse_id)
    if spouse_father_id := graph.father_map.get(spouse_id):
      ctx.spouse_father = create_person_context(graph, spouse_father_id)
    if spouse_mother_id := graph.mother_map.get(spouse_id):
      ctx.spouse_mother = create_person_context(graph, spouse_mother_id)

  if child_id := graph.child_map.get(person_id):
    ctx.child = create_person_context(graph, child_id)

  return ctx


def search_event(
  output_dir: Path | None,
  graph: graph_models.Graph,
  debug_ids: list[str] | None,
  person_id: str,
  event_type: graph_models.EventType,
  role: graph_models.Role,
  sex: graph_models.Sex,
  display_name: str = "",
  father_id: str | None = None,
  mother_id: str | None = None,
) -> list[graph_models.Source]:
  """Search OA API for an event with a specific role. Returns valid sources if found."""
  print(f"    [{event_type.value}] searching...", flush=True)
  start_time = time.time()
  ctx = create_context(graph, person_id, event_type, role)

  # Debug setup
  do_debug = output_dir is not None and debug_trace.should_debug(debug_ids, person_id)
  debug_dir = (
    debug_trace.get_debug_dir(output_dir, father_id, mother_id, person_id, event_type.value)
    if do_debug and output_dir
    else None
  )
  # Separate lists for Step 1 (search) and Step 2 (validate) debug data
  search_data: list[dict] = []
  validate_data: dict = {"fetched": [], "result": "nothing", "accepted_sources": [], "conflict_resolution": None}

  # Phases ordered by strictness: (use_last_name_only, record_type_open, event_type_open, relation_type_open)
  # False = use strict value, True = open (use None)
  # 2^4 = 16 phases, ordered from most strict to most open
  phases = [
    (False, False, False, False),  # all strict
    (True, False, False, False),  # name open
    (False, True, False, False),  # record_type open
    (False, False, True, False),  # event_type open
    (False, False, False, True),  # relation_type open
    (True, True, False, False),  # name + record_type open
    (True, False, True, False),  # name + event_type open
    (True, False, False, True),  # name + relation_type open
    (False, True, True, False),  # record_type + event_type open
    (False, True, False, True),  # record_type + relation_type open
    (False, False, True, True),  # event_type + relation_type open
    (True, True, True, False),  # name + record_type + event_type open
    (True, True, False, True),  # name + record_type + relation_type open
    (True, False, True, True),  # name + event_type + relation_type open
    (False, True, True, True),  # record_type + event_type + relation_type open
    (True, True, True, True),  # all open
  ]

  # Prepare name variants (child's last name only included for father searches)
  child_id = graph.child_map.get(person_id)
  full_names, last_names, child_extra_last_names = graph_querying.person_search_names(graph, person_id, sex, child_id)

  # Get known record types, event types, and relation types for this event/role
  known_record_types = oa_parsing.KNOWN_RECORD_TYPES.get(event_type, [])
  known_event_types = oa_parsing.KNOWN_EVENTS.get(event_type, [])
  known_relation_types = oa_parsing.KNOWN_QUERY_RELATIONS.get(role, [])

  # Infer year range
  year_start, year_end = infer_year_range(ctx)

  # Aggregate counts across all queries
  totals = {
    "queries": 0,
    "records": 0,
    "rejected_search": 0,
    "fetched": 0,
    "rejected_validate": 0,
    "accepted": 0,
    "api_hits": 0,
    "api_misses": 0,
  }

  # When we have child's extra last name variants, search ALL of them in phase 0
  # before returning, so we don't miss records with different first name spellings
  all_phase0_sources: list[graph_models.Source] = []

  for phase_num, (use_last_name, rt_open, et_open, rel_open) in enumerate(phases):
    # In phase 0 (full name search), also include child's extra last names
    if phase_num == 0 and child_extra_last_names:
      names = full_names + child_extra_last_names
    else:
      names = last_names if use_last_name else full_names
    record_types = [None] if rt_open else known_record_types
    event_types = [None] if et_open else known_event_types
    relation_types = [None] if rel_open else known_relation_types

    # Skip phase if we have no values to try
    if not names:
      continue
    if not record_types:
      record_types = [None]
    if not event_types:
      event_types = [None]
    if not relation_types:
      relation_types = [None]

    for name in names:
      for record_type in record_types:
        for ev_type in event_types:
          for relation_type in relation_types:
            totals["queries"] += 1
            sources, found_valid, search_entry, validate_entries = try_query(
              name=name,
              record_type=record_type,
              event_type=ev_type,
              relation_type=relation_type,
              year_start=year_start,
              year_end=year_end,
              ctx=ctx,
              person_id=person_id,
              sex=sex,
              graph=graph,
              phase_num=phase_num,
            )
            # Aggregate counts
            if "counts" in search_entry:
              for k in _COUNT_KEYS:
                totals[k] += search_entry["counts"].get(k, 0)
            if do_debug:
              search_data.append(search_entry)
              validate_data["fetched"].extend(validate_entries)

            if found_valid:
              # In phase 0 with child extra last names, accumulate and continue to next name
              # Don't return early - we need to search all name variants
              if phase_num == 0 and child_extra_last_names:
                # Extract ALL individually valid sources from validate_entries
                # (not just compatible ones returned in sources)
                for entry in validate_entries:
                  if entry.get("decision") == "accepted" and entry.get("source"):
                    all_phase0_sources.append(entry["source"])
                # Continue to next name (don't return yet)
              else:
                # Normal case: stop searching (broader queries won't help)
                elapsed = time.time() - start_time
                result_str = f"{len(sources)} accepted" if sources else "conflicting"
                print(_format_search_stats(totals, elapsed, result_str))
                if do_debug and debug_dir:
                  result = "conflicting" if not sources else "found"
                  validate_data["result"] = result
                  validate_data["accepted_sources"] = [s.source_id for s in sources]
                  debug_trace.write_trace(
                    debug_dir, ctx, search_data, validate_data, result, [s.source_id for s in sources]
                  )
                return sources

    # After phase 0 with child extra last names, check if we found anything
    if phase_num == 0 and child_extra_last_names and all_phase0_sources:
      elapsed = time.time() - start_time
      # Use child's places for disambiguation when sources conflict
      child_places = ctx.child.places if ctx.child else None
      compatible_sources = sources_are_compatible(all_phase0_sources, child_places)
      result_str = f"{len(compatible_sources)} accepted" if compatible_sources else "conflicting"
      print(_format_search_stats(totals, elapsed, result_str))
      if do_debug and debug_dir:
        result = "conflicting" if not compatible_sources else "found"
        validate_data["result"] = result
        validate_data["accepted_sources"] = [s.source_id for s in compatible_sources]
        debug_trace.write_trace(
          debug_dir, ctx, search_data, validate_data, result, [s.source_id for s in compatible_sources]
        )
      return compatible_sources

  elapsed = time.time() - start_time
  print(_format_search_stats(totals, elapsed, "not found"))
  if do_debug and debug_dir:
    validate_data["result"] = "not_found"
    debug_trace.write_trace(debug_dir, ctx, search_data, validate_data, "not_found", [])
  return []


def _make_record_url(archive: str, identifier: str) -> str:
  """Build the OpenArchieven URL for a record."""
  return f"https://www.openarchieven.nl/{archive}:{identifier}"


def try_query(
  name: str,
  record_type: str | None,
  event_type: str | None,
  relation_type: str | None,
  year_start: int | None,
  year_end: int | None,
  ctx: SearchContext,
  person_id: str,
  sex: graph_models.Sex,
  graph: graph_models.Graph,
  phase_num: int = 0,
  eventplace: str | None = None,
) -> tuple[list[graph_models.Source], bool, dict, list[dict]]:
  """Execute a single query and validate results.

  Returns:
    (sources, found_valid, search_entry, validate_entries) where:
    - sources: list of valid sources to use (empty if conflicting or none found)
    - found_valid: True if any valid sources were found (signals to stop searching)
    - search_entry: dict with Step 1 data (search params, records, decisions)
    - validate_entries: list of dicts with Step 2 data (fetched records with Source objects)
  """
  responses, hit_page_limit = oa_api.search_all(
    name=name,
    record_type=record_type,
    event_type=event_type,
    relation_type=relation_type,
    year_start=year_start,
    year_end=year_end,
    eventplace=eventplace,
  )

  # Build params once for debug_info
  params = {
    "name": name,
    "record_type": record_type,
    "event_type": event_type,
    "relation_type": relation_type,
    "year_start": year_start,
    "year_end": year_end,
    "eventplace": eventplace,
  }

  # If we hit the page limit (1000+ results), skip as too broad
  if hit_page_limit:
    print(f"        [skip] 1000+ search results for '{name}'")
    urls = [url for url, _, _ in responses]
    api_hits = sum(1 for _, _, from_cache in responses if from_cache)
    api_misses = len(responses) - api_hits
    search_entry = {
      "phase": phase_num,
      "params": params,
      "search_urls": urls,
      "total_records": 0,
      "records": [],
      "passed_to_step2": [],
      "skipped": "1000+ search results",
      "counts": {
        "records": 0,
        "rejected_search": 0,
        "fetched": 0,
        "rejected_validate": 0,
        "accepted": 0,
        "api_hits": api_hits,
        "api_misses": api_misses,
      },
    }
    return [], False, search_entry, []

  records: list[dict] = []
  search_urls: list[str] = []
  api_hits = 0
  api_misses = 0
  for url, data, from_cache in responses:
    search_urls.append(url)
    records.extend(data.get("response", {}).get("docs", []))
    if from_cache:
      api_hits += 1
    else:
      api_misses += 1

  valid_sources: list[graph_models.Source] = []
  search_records: list[dict] = []  # Step 1 record entries
  validate_entries: list[dict] = []  # Step 2 fetched entries
  counts = {
    "records": len(records),
    "rejected_search": 0,
    "fetched": 0,
    "rejected_validate": 0,
    "accepted": 0,
    "api_hits": api_hits,
    "api_misses": api_misses,
  }

  # First pass: filter records using search result data (name, role, event type)
  records_to_fetch: list[tuple[str, str, str]] = []  # (archive, identifier, record_id)
  for record in records:
    archive = record.get("archive_code")
    identifier = record.get("identifier")
    if not archive or not identifier:
      continue

    record_id = f"{archive}:{identifier}"
    record_url = _make_record_url(archive, identifier)

    # Try to reject from search result alone
    reject_reason = can_reject_from_search_result(record, ctx)
    search_record = {
      "record_id": record_id,
      "url": record_url,
      "personname": record.get("personname"),
      "sourcetype": record.get("sourcetype"),
      "relationtype": record.get("relationtype"),
      "decision": "rejected" if reject_reason else "pass",
      "reason": reject_reason,
    }
    search_records.append(search_record)

    if reject_reason:
      counts["rejected_search"] += 1
      continue

    records_to_fetch.append((archive, identifier, record_id))

  passed_to_step2 = [r[2] for r in records_to_fetch]

  # Skip if too many records to fetch (query too broad)
  if len(records_to_fetch) > 50:
    print(f"        [skip] {len(records_to_fetch)} records to fetch for '{name}'")
    counts["rejected_search"] += len(records_to_fetch)
    # Mark all as too_broad in search records
    for search_record in search_records:
      if search_record["decision"] == "pass":
        search_record["decision"] = "rejected"
        search_record["reason"] = "50+ records to fetch"
    search_entry = {
      "phase": phase_num,
      "params": params,
      "search_urls": search_urls,
      "total_records": len(records),
      "records": search_records,
      "passed_to_step2": [],
      "skipped": "50+ records to fetch",
      "counts": counts,
    }
    return [], False, search_entry, []

  # Second pass: fetch and validate each record
  for archive, identifier, record_id in records_to_fetch:
    counts["fetched"] += 1
    show_url, record_data, from_cache = oa_api.show(archive, identifier)
    record_url = _make_record_url(archive, identifier)
    if from_cache:
      counts["api_hits"] += 1
    else:
      counts["api_misses"] += 1

    # Handle empty/invalid API response
    if record_data is None:
      counts["rejected_search"] += 1
      validate_entries.append(
        {
          "record_id": record_id,
          "url": record_url,
          "source": None,
          "decision": "rejected",
          "reasons": ["empty or invalid API response"],
        }
      )
      continue

    source = oa_parsing.to_source(archive, identifier, show_url, record_data, expected_sex=sex)

    # Handle unknown event type
    if source is None:
      source_type = record_data.get("Source", {}).get("SourceType", "unknown")
      event_type_str = ""
      ev = record_data.get("Event")
      if isinstance(ev, list) and ev:
        event_type_str = ev[0].get("EventType", "")
      elif isinstance(ev, dict):
        event_type_str = ev.get("EventType", "")
      unknown_types.append((show_url, f"source:{source_type}, event:{event_type_str}"))
      counts["rejected_search"] += 1
      validate_entries.append(
        {
          "record_id": record_id,
          "url": record_url,
          "source": None,
          "decision": "rejected",
          "reasons": [f"unknown type: {source_type}/{event_type_str}"],
        }
      )
      continue

    # Validate full source
    valid, reasons, is_soft_rejection = validate_source(source, ctx, sex, graph, person_id)

    if valid:
      counts["accepted"] += 1
      valid_sources.append(source)
      validate_entries.append(
        {
          "record_id": record_id,
          "url": record_url,
          "source": source,
          "decision": "accepted",
          "reasons": [],
        }
      )
    else:
      counts["rejected_validate"] += 1
      validate_entries.append(
        {
          "record_id": record_id,
          "url": record_url,
          "source": source,
          "decision": "rejected",
          "reasons": reasons,
        }
      )

  # Build search entry for Step 1
  search_entry = {
    "phase": phase_num,
    "params": params,
    "search_urls": search_urls,
    "total_records": len(records),
    "records": search_records,
    "passed_to_step2": passed_to_step2,
    "counts": counts,
  }

  if not valid_sources:
    return [], False, search_entry, validate_entries

  # Check if sources are compatible (filters sparse sources or by place if needed)
  child_places = ctx.child.places if ctx.child else None
  compatible_sources = sources_are_compatible(valid_sources, child_places)
  if compatible_sources:
    return compatible_sources, True, search_entry, validate_entries

  # Conflicting sources - warn and return nothing
  source_ids = [s.source_id for s in valid_sources]
  print(f"  WARNING: {len(valid_sources)} CONFLICTING sources: {source_ids}")
  return [], True, search_entry, validate_entries


def _is_place_only_conflict(sources: list[graph_models.Source]) -> bool:
  """Check if sources conflict only on place, not on other fields.

  Returns True if:
  - No non-DatePlace facts conflict (names, ages, etc. all compatible)
  - No DatePlace date conflicts (only place differs)
  - Event dates are compatible (only event place differs)
  """
  if len(sources) <= 1:
    return True

  # Check role_facts: group by (role, fact_type), compare values
  facts_by_key: dict[tuple[graph_models.Role, graph_models.RoleFactType], list] = {}

  for source in sources:
    for fact in source.role_facts:
      key = (fact.role, fact.fact_type)
      if key not in facts_by_key:
        facts_by_key[key] = []

      existing_values = facts_by_key[key]

      if existing_values:
        # For DatePlace facts, only check date compatibility (ignore place)
        if isinstance(fact.value, graph_models.DatePlace):
          for existing in existing_values:
            # If dates conflict, it's not a place-only conflict
            if (
              isinstance(existing, graph_models.DatePlace)
              and fact.value.date
              and existing.date
              and not _dates_compatible(fact.value.date, existing.date)
            ):
              return False
        else:
          # For non-DatePlace facts, check full compatibility
          if not any(_values_compatible(fact.value, existing) for existing in existing_values):
            return False

      facts_by_key[key].append(fact.value)

  # Check event compatibility: only dates, ignore places
  events_by_type: dict[graph_models.EventType, list[graph_models.DatePlace]] = {}
  for source in sources:
    if source.event:
      if source.event_type not in events_by_type:
        events_by_type[source.event_type] = []

      existing_events = events_by_type[source.event_type]
      for existing in existing_events:
        # If event dates conflict, it's not a place-only conflict
        if source.event.date and existing.date and not _dates_compatible(source.event.date, existing.date):
          return False

      events_by_type[source.event_type].append(source.event)

  return True


# Required roles for key field matching by event type
_KEY_FIELD_ROLES: dict[graph_models.EventType, dict[str, list[graph_models.Role]]] = {
  graph_models.EventType.BIRTH: {
    "target": [graph_models.Role.CHILD],
    "father": [graph_models.Role.FATHER],
    "mother": [graph_models.Role.MOTHER],
  },
  graph_models.EventType.DEATH: {
    "target": [graph_models.Role.DECEASED],
    "father": [graph_models.Role.FATHER],
    "mother": [graph_models.Role.MOTHER],
  },
  graph_models.EventType.MARRIAGE: {
    "husband": [graph_models.Role.HUSBAND],
    "wife": [graph_models.Role.WIFE],
    "husband_father": [graph_models.Role.HUSBAND_FATHER],
    "husband_mother": [graph_models.Role.HUSBAND_MOTHER],
    "wife_father": [graph_models.Role.WIFE_FATHER],
    "wife_mother": [graph_models.Role.WIFE_MOTHER],
  },
}


def _extract_names_for_roles(source: graph_models.Source, roles: list[graph_models.Role]) -> list[graph_models.Name]:
  """Extract names from source for any of the given roles."""
  names: list[graph_models.Name] = []
  for fact in source.role_facts:
    if isinstance(fact, graph_models.NameFact) and fact.role in roles:
      names.append(fact.value)
  return names


def _key_fields_match(sources: list[graph_models.Source]) -> bool:
  """Check if sources have required fields PRESENT and MATCHING.

  For BIRTH sources: child name, birth date, father name, mother name
  For DEATH sources: deceased name, death date, father name, mother name
  For MARRIAGE sources: husband name, wife name, marriage date, all 4 parent names

  Returns False if any required field is missing or doesn't match.
  """
  if len(sources) <= 1:
    return True

  # All sources must be same event type
  event_types = {s.event_type for s in sources}
  if len(event_types) != 1:
    return False

  event_type = sources[0].event_type
  role_config = _KEY_FIELD_ROLES.get(event_type)
  if not role_config:
    return False  # Unknown event type, can't verify key fields

  # Check event date is present in all sources and matches
  event_dates = [s.event.date for s in sources if s.event and s.event.date]
  if len(event_dates) != len(sources):
    return False  # Event date missing in some sources
  # All dates must be compatible
  for i in range(1, len(event_dates)):
    if not _dates_compatible(event_dates[0], event_dates[i]):
      return False

  # Check each required role has names present and matching
  for _role_key, roles in role_config.items():
    # Extract names for this role from each source
    names_per_source: list[list[graph_models.Name]] = []
    for source in sources:
      names = _extract_names_for_roles(source, roles)
      if not names:
        return False  # Name missing in this source
      names_per_source.append(names)

    # All sources must have at least one matching name for this role
    # Compare first source's names with all others
    first_names = names_per_source[0]
    for other_names in names_per_source[1:]:
      # At least one name from first must match at least one from other
      if not any(samish_name(n1, n2) for n1 in first_names for n2 in other_names):
        return False

  return True


# Required parent roles by event type for sparse source filtering
_PARENT_ROLES_BY_EVENT: dict[graph_models.EventType, list[graph_models.Role]] = {
  graph_models.EventType.BIRTH: [graph_models.Role.FATHER, graph_models.Role.MOTHER],
  graph_models.EventType.DEATH: [graph_models.Role.FATHER, graph_models.Role.MOTHER],
  graph_models.EventType.MARRIAGE: [
    graph_models.Role.HUSBAND_FATHER,
    graph_models.Role.HUSBAND_MOTHER,
    graph_models.Role.WIFE_FATHER,
    graph_models.Role.WIFE_MOTHER,
  ],
}


def _source_has_parent_names(source: graph_models.Source) -> bool:
  """Check if source has all required parent names for its event type."""
  required_roles = _PARENT_ROLES_BY_EVENT.get(source.event_type, [])
  if not required_roles:
    return True  # Unknown event type, don't filter

  # Check each required role has a NameFact
  for role in required_roles:
    has_name = any(isinstance(fact, graph_models.NameFact) and fact.role == role for fact in source.role_facts)
    if not has_name:
      return False

  return True


def _filter_sparse_sources(sources: list[graph_models.Source]) -> list[graph_models.Source]:
  """Filter out sources lacking parent names when richer sources exist.

  If some sources have parent names and some don't, keep only those with parents.
  If all sources have parents or none do, return all sources unchanged.
  """
  if len(sources) <= 1:
    return sources

  rich_sources = [s for s in sources if _source_has_parent_names(s)]

  # Only filter if we have a mix (some rich, some sparse)
  if 0 < len(rich_sources) < len(sources):
    return rich_sources

  return sources


def _sources_are_compatible(sources: list[graph_models.Source]) -> bool:
  """Internal: Check if all sources are compatible (no conflicting facts).

  Sources conflict if they have different values for the same (role, fact_type),
  or if their events (date/place) conflict for the same event type.
  Sources are compatible if their facts can all be true simultaneously.

  Exception: If conflict is place-only and key fields (name, date, parent names)
  all match, sources are treated as compatible (same record from different archives).
  """
  if len(sources) <= 1:
    return True

  # Group facts by (role, fact_type) and check for conflicts
  facts_by_key: dict[tuple[graph_models.Role, graph_models.RoleFactType], list] = {}
  has_conflict = False

  for source in sources:
    for fact in source.role_facts:
      key = (fact.role, fact.fact_type)
      if key not in facts_by_key:
        facts_by_key[key] = []

      existing_values = facts_by_key[key]

      # Check compatibility with existing values
      if existing_values and not any(_values_compatible(fact.value, existing) for existing in existing_values):
        has_conflict = True

      facts_by_key[key].append(fact.value)

  # Also check event compatibility (date/place of the event itself)
  events_by_type: dict[graph_models.EventType, list[graph_models.DatePlace]] = {}
  for source in sources:
    if source.event:
      if source.event_type not in events_by_type:
        events_by_type[source.event_type] = []

      existing_events = events_by_type[source.event_type]
      if existing_events and not any(_values_compatible(source.event, existing) for existing in existing_events):
        has_conflict = True

      events_by_type[source.event_type].append(source.event)

  if has_conflict:
    # Exception: place-only conflict with all key fields matching
    return _is_place_only_conflict(sources) and _key_fields_match(sources)

  return True


def sources_are_compatible(
  sources: list[graph_models.Source], child_places: list[str] | None = None
) -> list[graph_models.Source]:
  """Return compatible sources, filtering sparse sources or by place if needed.

  First checks compatibility. If conflict detected, tries:
  1. Filter out sources lacking parent names (sparse sources)
  2. Filter to sources matching child's places (place-based disambiguation)

  Returns the compatible sources list, or empty list if incompatible.
  """
  if _sources_are_compatible(sources):
    return sources

  # Conflict detected - try filtering sparse sources
  filtered = _filter_sparse_sources(sources)
  if len(filtered) < len(sources) and len(filtered) > 0 and _sources_are_compatible(filtered):
    return filtered

  # Try place-based disambiguation if child places are known
  if child_places:
    place_filtered = _filter_by_child_places(sources, child_places)
    if len(place_filtered) < len(sources) and len(place_filtered) > 0:
      if _sources_are_compatible(place_filtered):
        return place_filtered
      # Try combining sparse + place filtering
      sparse_and_place = _filter_sparse_sources(place_filtered)
      if len(sparse_and_place) > 0 and _sources_are_compatible(sparse_and_place):
        return sparse_and_place

  return []


def _filter_by_child_places(sources: list[graph_models.Source], child_places: list[str]) -> list[graph_models.Source]:
  """Filter sources to prefer those from the same places as the child.

  If the child is associated with certain places (e.g., Drunen), prefer
  birth/death/marriage records from those places over records from other locations.
  This helps disambiguate when multiple people have the same name.
  """
  if not child_places or len(sources) <= 1:
    return sources

  # Normalize child places for comparison
  child_places_normalized = {p.lower().strip() for p in child_places}

  def source_matches_child_place(source: graph_models.Source) -> bool:
    """Check if source's event place matches any child place."""
    if source.event and source.event.place:
      source_place = source.event.place.lower().strip()
      for child_place in child_places_normalized:
        if _places_compatible(source_place, child_place):
          return True
    return False

  matching_sources = [s for s in sources if source_matches_child_place(s)]

  # Only filter if we have some matching sources (don't filter to empty)
  if matching_sources:
    return matching_sources

  return sources


def _dates_compatible(date1: graph_models.Date, date2: graph_models.Date, day_tolerance: int = 2) -> bool:
  """Check if two dates are compatible (non-None fields must match, with tolerance).

  Allows for transcription errors:
  - Same day + month off by 1 (e.g., 24 June vs 24 July)
  - Same month + day off by up to day_tolerance
  """
  if date1.year != date2.year:
    return False

  month_match = not (date1.month and date2.month) or date1.month == date2.month
  day_match = not (date1.day and date2.day) or date1.day == date2.day
  month_off_by_one = date1.month and date2.month and abs(date1.month - date2.month) == 1
  day_within_tolerance = date1.day and date2.day and abs(date1.day - date2.day) <= day_tolerance
  days_exact_match = date1.day and date2.day and date1.day == date2.day

  # Same day + month off by 1 (transcription error like 24 June vs 24 July)
  # Only when both days are present and equal
  if days_exact_match and month_off_by_one:
    return True

  # Same month + day within tolerance
  return month_match and (day_match or day_within_tolerance)


def _places_compatible(place1: str, place2: str) -> bool:
  """Check if two place names are compatible (fuzzy match for spelling variations)."""
  from rapidfuzz.distance import Levenshtein

  p1 = place1.lower().strip()
  p2 = place2.lower().strip()
  if p1 == p2:
    return True
  # Allow small spelling variations (e.g., Nieuwkuijk vs Nieuwkuyk)
  max_distance = max(2, len(min(p1, p2, key=len)) // 5)  # ~20% of shorter string
  return Levenshtein.distance(p1, p2) <= max_distance


def _values_compatible(val1: object, val2: object) -> bool:
  """Check if two fact values are compatible (can both be true)."""
  # Same value
  if val1 == val2:
    return True

  # Name: use fuzzy matching
  if isinstance(val1, graph_models.Name) and isinstance(val2, graph_models.Name):
    return samish_name(val1, val2)

  # Date: compatible if non-None fields match
  if isinstance(val1, graph_models.Date) and isinstance(val2, graph_models.Date):
    return _dates_compatible(val1, val2)

  # DatePlace: compatible if non-None fields match
  if isinstance(val1, graph_models.DatePlace) and isinstance(val2, graph_models.DatePlace):
    # Dates must be compatible if both present
    if val1.date and val2.date and not _dates_compatible(val1.date, val2.date):
      return False
    # Places must be similar if both present (fuzzy match for spelling variations)
    return not (val1.place and val2.place and not _places_compatible(val1.place, val2.place))

  # Different values for same fact type = conflict
  return False


def can_reject_from_search_result(record: dict, ctx: SearchContext) -> str | None:
  """Quick rejection based on search result fields. Returns reason string or None."""
  # Try to reject by source type (record type)
  if sourcetype := record.get("sourcetype"):
    mapped_event = _lookup_event_type(sourcetype)
    if mapped_event is not None and mapped_event != ctx.target_event:
      return f"wrong event: {sourcetype}={mapped_event.value}, want {ctx.target_event.value}"

  # Try to reject by relation type
  if relationtype := record.get("relationtype"):
    mapped_role = _lookup_role(relationtype)
    if mapped_role is not None and mapped_role != ctx.target_role:
      return f"wrong role: {relationtype}={mapped_role.value}, want {ctx.target_role.value}"

  # Try to reject by name (fuzzy full name match)
  if personname := record.get("personname"):
    parsed_name = _parse_search_name(personname)
    if parsed_name is not None and not any(samish_name(parsed_name, expected) for expected in ctx.target.names):
      return f"name mismatch: '{personname}' !~ {[str(n) for n in ctx.target.names]}"

  return None


def _lookup_event_type(sourcetype: str) -> graph_models.EventType | None:
  """Map a sourcetype string to an EventType, if known."""
  normalized = sourcetype.lower()
  # Strip "other:" prefix if present (API sometimes prefixes types this way)
  if normalized.startswith("other:"):
    normalized = normalized[6:]
  for event_type, values in oa_parsing.KNOWN_RECORD_TYPES.items():
    if normalized in [v.lower() for v in values]:
      return event_type
  return None


def _lookup_role(relationtype: str) -> graph_models.Role | None:
  """Map a relationtype string to a Role, if known."""
  normalized = relationtype.lower()
  for role, values in oa_parsing.KNOWN_QUERY_RELATIONS.items():
    if normalized in [v.lower() for v in values]:
      return role
  return None


def _parse_search_name(personname: str) -> graph_models.Name | None:
  """Parse a personname string from search results into a Name object."""
  # Search results have names like "Jan Jansen" or "# Jansen-Walet"
  # Strip leading # or other markers
  cleaned = personname.lstrip("#").strip()
  if not cleaned:
    return None

  parts = cleaned.split()
  if len(parts) == 0:
    return None
  elif len(parts) == 1:
    # Just a last name
    return graph_models.Name(first="", last=parts[0])
  else:
    # First + last (potentially with prefix)
    first = parts[0]
    last = parts[-1]
    return graph_models.Name(first=first, last=last)


def validate_source_completeness(source: graph_models.Source, ctx: SearchContext) -> list[str]:
  """Reject sources missing required fields (names + event year).

  A source must have all required fields to be useful for tree building.
  Without these, we can't validate or build reliable connections.

  Required fields by event type:
  - BIRTH: Child name, Father name, Mother name, Event year
  - DEATH: Deceased name, Father name, Mother name, Event year
  - MARRIAGE: Husband, Wife, 4 parent names, Event year
  """
  reasons: list[str] = []

  # Require event year
  if not source.event or not source.event.date or not source.event.date.year:
    reasons.append("missing event year")
    return reasons  # Can't validate anything without year

  # Require main subject name
  target_names = extract_names_for_roles(source, [ctx.target_role])
  if not target_names:
    reasons.append(f"missing {ctx.target_role.value} name")

  # Require parent names for BIRTH/DEATH
  if source.event_type in [graph_models.EventType.BIRTH, graph_models.EventType.DEATH]:
    if not extract_names_for_roles(source, [graph_models.Role.FATHER]):
      reasons.append("missing father name")
    if not extract_names_for_roles(source, [graph_models.Role.MOTHER]):
      reasons.append("missing mother name")

  # Require all names for MARRIAGE
  if source.event_type == graph_models.EventType.MARRIAGE:
    required = [
      (graph_models.Role.HUSBAND, "husband"),
      (graph_models.Role.WIFE, "wife"),
      (graph_models.Role.HUSBAND_FATHER, "husband's father"),
      (graph_models.Role.HUSBAND_MOTHER, "husband's mother"),
      (graph_models.Role.WIFE_FATHER, "wife's father"),
      (graph_models.Role.WIFE_MOTHER, "wife's mother"),
    ]
    for role, label in required:
      if not extract_names_for_roles(source, [role]):
        reasons.append(f"missing {label} name")

  return reasons


def validate_source(
  source: graph_models.Source,
  ctx: SearchContext,
  expected_sex: graph_models.Sex,
  graph: graph_models.Graph,
  person_id: str,
) -> tuple[bool, list[str], bool]:
  """Check if source matches SearchContext. Returns (valid, rejection_reasons, is_soft_rejection).

  NOTE: We intentionally do NOT validate on place (birth, marriage, or death).
  Place is used only for narrowing search queries when results exceed limits.
  A person born in Oosterhout could marry in Amsterdam and die in Rotterdam.

  is_soft_rejection=True means the source should not be cached (can be re-evaluated later).
  """
  reasons: list[str] = []
  is_soft_rejection = False

  # Validate event type matches what we're searching for
  if source.event_type != ctx.target_event:
    return False, [f"wrong event type: source is {source.event_type.value}, want {ctx.target_event.value}"], False

  # Validate source has all required fields (names + event year)
  completeness_reasons = validate_source_completeness(source, ctx)
  if completeness_reasons:
    return False, completeness_reasons, False

  # Validate sex (may return soft rejection)
  sex_reasons, sex_is_soft = validate_target_sex(source, ctx, expected_sex, graph, person_id)
  reasons.extend(sex_reasons)
  if sex_is_soft:
    is_soft_rejection = True

  # Validate everything else (all hard rejections)
  reasons.extend(validate_target_name(source, ctx))
  reasons.extend(validate_target_birth_date(source, ctx))
  reasons.extend(validate_target_age(source, ctx))
  reasons.extend(validate_parent_names(source, ctx))
  reasons.extend(validate_spouse_name(source, ctx))
  reasons.extend(validate_spouse_parent_names(source, ctx))

  return len(reasons) == 0, reasons, is_soft_rejection


def validate_target_sex(
  source: graph_models.Source,
  ctx: SearchContext,
  expected_sex: graph_models.Sex,
  graph: graph_models.Graph,
  person_id: str,
) -> tuple[list[str], bool]:
  """Check if source's target person sex matches expected sex.

  Returns (rejection_reasons, is_soft_rejection).
  - is_soft_rejection=True means the source should not be cached (can be re-evaluated later).
  """
  # Check if source has a SexFact for target
  source_has_sex = any(
    isinstance(fact, graph_models.SexFact) and fact.role == ctx.target_role for fact in source.role_facts
  )

  if source_has_sex:
    # Original logic: reject if conflict
    for fact in source.role_facts:
      if isinstance(fact, graph_models.SexFact) and fact.role == ctx.target_role and fact.value != expected_sex:
        return [f"sex mismatch: source says {fact.value.value}, expected {expected_sex.value}"], False
    return [], False  # Passed - explicit sex matches

  # Source has no sex fact - check if sex is established from prior sources
  sex_establishing_names = graph_querying.person_sex_establishing_names(graph, person_id, expected_sex)

  if sex_establishing_names:
    # Sex is established - require EXACT name match against names from
    # the sources that established sex (not just any known names)
    source_names = extract_names_for_roles(source, [ctx.target_role])
    if not source_names or not any(
      exact_name_match(sn, established_name) for sn in source_names for established_name in sex_establishing_names
    ):
      return ["no sex fact + no exact name match with sex-establishing source"], False  # Hard rejection
    return [], False  # Passed - exact name match found

  # Sex NOT established - soft rejection (don't cache)
  return ["no sex fact and sex not yet established"], True


def validate_target_name(source: graph_models.Source, ctx: SearchContext) -> list[str]:
  """Check if source's target person name matches expected names."""
  if not ctx.target.names:
    return []

  source_target_names = extract_names_for_roles(source, [ctx.target_role])
  if source_target_names and not names_match(source_target_names, ctx.target.names):
    return [f"target name mismatch: {source_target_names} vs {ctx.target.names}"]

  return []


def validate_target_birth_date(source: graph_models.Source, ctx: SearchContext) -> list[str]:
  """Check if source's target birth date matches expected birth dates."""
  if not ctx.target.birth_dates:
    return []

  # Extract birth dates from source for the target role
  source_birth_dates: list[graph_models.Date] = []
  for fact in source.role_facts:
    if isinstance(fact, graph_models.BirthFact) and fact.role == ctx.target_role and fact.value.date:
      source_birth_dates.append(fact.value.date)

  if not source_birth_dates:
    return []

  # Check if any source birth date is compatible with any expected birth date
  for source_date in source_birth_dates:
    for expected_date in ctx.target.birth_dates:
      if _dates_compatible(source_date, expected_date):
        return []

  return [f"target birth date mismatch: {source_birth_dates} vs {ctx.target.birth_dates}"]


def validate_target_age(source: graph_models.Source, ctx: SearchContext) -> list[str]:
  """Check if source's target age is compatible with expected birth range from child.

  If we know child's birth year, parent was born (child_birth - 50) to (child_birth - 15).
  If source has event date + age, implied birth = event_year - age.
  Check if implied birth falls within expected range.
  """
  # Need both: child birth dates and source event + age
  if not ctx.child or not ctx.child.birth_dates:
    return []

  # Get source event date
  if not source.event or not source.event.date:
    return []
  event_year = source.event.date.year

  # Get age from source for target role
  source_age = None
  for fact in source.role_facts:
    if isinstance(fact, graph_models.AgeYearsFact) and fact.role == ctx.target_role:
      source_age = fact.value
      break

  if source_age is None:
    return []

  # Calculate implied birth year from source
  implied_birth_year = event_year - source_age

  # Calculate expected birth range from child's birth
  child_birth_years = [d.year for d in ctx.child.birth_dates]
  min_child_birth = min(child_birth_years)
  max_child_birth = max(child_birth_years)

  # Parent was 15-50 when child born
  expected_birth_min = min_child_birth - 50  # Parent at most 50 when youngest child born
  expected_birth_max = max_child_birth - 15  # Parent at least 15 when oldest child born

  # Allow some margin for date imprecision
  margin = 2
  if implied_birth_year < expected_birth_min - margin or implied_birth_year > expected_birth_max + margin:
    return [
      f"age mismatch: source implies birth {implied_birth_year}, expected {expected_birth_min}-{expected_birth_max}"
    ]

  return []


def _names_match_last_only(source_names: list[graph_models.Name], expected_names: list[graph_models.Name]) -> bool:
  """Check if any source name matches any expected name by last name only."""
  for sn in source_names:
    for en in expected_names:
      if samish_name(sn, en, last_only=True):
        return True
  return False


def validate_parent_names(source: graph_models.Source, ctx: SearchContext) -> list[str]:
  """Check if source's parent names match expected names.

  For birth/death sources: parents (father + mother) are required.
  For marriage sources: all 4 parent roles are required.

  Allows first/second name mismatch (like place-only conflicts) when:
  - Last name matches
  - Other parent has full name match (key field present)
  """
  reasons: list[str] = []

  # Birth and death sources must have parent names (father + mother)
  if source.event_type in [graph_models.EventType.BIRTH, graph_models.EventType.DEATH] and (
    graph_models.Role.FATHER not in source.role_map or graph_models.Role.MOTHER not in source.role_map
  ):
    reasons.append(f"{source.event_type.value} source missing parents")
    return reasons

  # Marriage sources must have all 4 parent roles
  if source.event_type == graph_models.EventType.MARRIAGE:
    required_roles = [
      graph_models.Role.HUSBAND_FATHER,
      graph_models.Role.HUSBAND_MOTHER,
      graph_models.Role.WIFE_FATHER,
      graph_models.Role.WIFE_MOTHER,
    ]
    missing = [r for r in required_roles if r not in source.role_map]
    if missing:
      reasons.append(f"marriage source missing parents: {[r.value for r in missing]}")
      return reasons

  # Extract names for both parents
  father_roles = [graph_models.Role.FATHER, graph_models.Role.HUSBAND_FATHER, graph_models.Role.WIFE_FATHER]
  mother_roles = [graph_models.Role.MOTHER, graph_models.Role.HUSBAND_MOTHER, graph_models.Role.WIFE_MOTHER]
  source_father_names = extract_names_for_roles(source, father_roles)
  source_mother_names = extract_names_for_roles(source, mother_roles)

  # Check full name matches first
  father_full_match = (
    not ctx.father
    or not ctx.father.names
    or not source_father_names
    or names_match(source_father_names, ctx.father.names)
  )
  mother_full_match = (
    not ctx.mother
    or not ctx.mother.names
    or not source_mother_names
    or names_match(source_mother_names, ctx.mother.names)
  )

  if father_full_match and mother_full_match:
    return []  # Both match fully

  # Check last-name-only matches
  father_last_match = (
    not ctx.father
    or not ctx.father.names
    or not source_father_names
    or _names_match_last_only(source_father_names, ctx.father.names)
  )
  mother_last_match = (
    not ctx.mother
    or not ctx.mother.names
    or not source_mother_names
    or _names_match_last_only(source_mother_names, ctx.mother.names)
  )

  # Allow first name mismatch if:
  # - Last name matches for the mismatched parent
  # - Other parent has full name match (key field present and matching)
  if not father_full_match:
    if father_last_match and mother_full_match:
      pass  # Accept: father last name matches, mother is key field with full match
    else:
      reasons.append(f"father name mismatch: {source_father_names} vs {ctx.father.names}")

  if not mother_full_match:
    if mother_last_match and father_full_match:
      pass  # Accept: mother last name matches, father is key field with full match
    else:
      reasons.append(f"mother name mismatch: {source_mother_names} vs {ctx.mother.names}")

  return reasons


def validate_spouse_name(source: graph_models.Source, ctx: SearchContext) -> list[str]:
  """Check if source's spouse name matches expected names."""
  if not ctx.spouse or not ctx.spouse.names:
    return []

  # Determine spouse role based on target role
  if ctx.target_role == graph_models.Role.HUSBAND:
    spouse_role = graph_models.Role.WIFE
  elif ctx.target_role == graph_models.Role.WIFE:
    spouse_role = graph_models.Role.HUSBAND
  else:
    # For non-marriage events (death), check both
    spouse_role = None

  if spouse_role:
    source_spouse_names = extract_names_for_roles(source, [spouse_role])
  else:
    source_spouse_names = extract_names_for_roles(source, [graph_models.Role.HUSBAND, graph_models.Role.WIFE])

  if source_spouse_names and not names_match(source_spouse_names, ctx.spouse.names):
    # Check if previous spouse matches (remarriage case)
    # e.g., death record says "weduwe van Petrus Smulders" - if our known spouse is Petrus, accept
    if source.previous_spouse and any(samish_name(source.previous_spouse, n) for n in ctx.spouse.names):
      return []  # Accept - previous spouse matches our known spouse

    return [f"spouse name mismatch: {source_spouse_names} vs {ctx.spouse.names}"]

  return []


def validate_spouse_parent_names(source: graph_models.Source, ctx: SearchContext) -> list[str]:
  """Check if source's spouse's parent names match expected names (for marriage records)."""
  reasons: list[str] = []

  # Determine spouse's parent roles based on target role
  if ctx.target_role == graph_models.Role.HUSBAND:
    spouse_father_role = graph_models.Role.WIFE_FATHER
    spouse_mother_role = graph_models.Role.WIFE_MOTHER
  elif ctx.target_role == graph_models.Role.WIFE:
    spouse_father_role = graph_models.Role.HUSBAND_FATHER
    spouse_mother_role = graph_models.Role.HUSBAND_MOTHER
  else:
    return reasons

  if ctx.spouse_father and ctx.spouse_father.names:
    source_names = extract_names_for_roles(source, [spouse_father_role])
    if source_names and not names_match(source_names, ctx.spouse_father.names):
      reasons.append(f"spouse father name mismatch: {source_names} vs {ctx.spouse_father.names}")

  if ctx.spouse_mother and ctx.spouse_mother.names:
    source_names = extract_names_for_roles(source, [spouse_mother_role])
    if source_names and not names_match(source_names, ctx.spouse_mother.names):
      reasons.append(f"spouse mother name mismatch: {source_names} vs {ctx.spouse_mother.names}")

  return reasons


def extract_names_for_roles(source: graph_models.Source, roles: list[graph_models.Role]) -> list[graph_models.Name]:
  """Extract names from source for any of the given roles."""
  names: list[graph_models.Name] = []
  for fact in source.role_facts:
    if isinstance(fact, graph_models.NameFact) and fact.role in roles:
      names.append(fact.value)
  return names


def names_match(source_names: list[graph_models.Name], expected_names: list[graph_models.Name]) -> bool:
  """Check if any source name matches any expected name using fuzzy matching."""
  for sn in source_names:
    for en in expected_names:
      if samish_name(sn, en):
        return True
  return False
