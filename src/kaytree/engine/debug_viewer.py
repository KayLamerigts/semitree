"""Debug viewer for inspecting search debug traces.

Pretty-prints the debug data from a test run for a specific person,
with optional URL tracing.
"""

import json
from pathlib import Path

from rich.console import Console


def find_couple_folder(debug_dir: Path, person_id: str) -> Path | None:
  """Find the couple folder containing this person.

  Person ID can be in format 'person:42' or just '42'.
  Looks for folders like '42_*' or '*_42'.
  """
  # Extract numeric part
  if person_id.startswith("person:"):
    person_num = person_id[7:]
  elif person_id.startswith("init:"):
    person_num = person_id.replace(":", "_")
  else:
    person_num = person_id

  # Look for matching couple folders
  for folder in debug_dir.iterdir():
    if not folder.is_dir():
      continue
    parts = folder.name.split("_", 1)
    if len(parts) == 2:
      if parts[0] == person_num or parts[1] == person_num:
        return folder

  return None


def find_person_events(couple_folder: Path, person_id: str) -> list[Path]:
  """Find all event folders for a person within a couple folder.

  Returns list of paths like: couple_folder/42_birth_000/, couple_folder/42_death_000/
  """
  # Extract numeric part
  if person_id.startswith("person:"):
    person_num = person_id[7:]
  elif person_id.startswith("init:"):
    person_num = person_id.replace(":", "_")
  else:
    person_num = person_id

  events = []
  for folder in sorted(couple_folder.iterdir()):
    if folder.is_dir() and folder.name.startswith(f"{person_num}_"):
      events.append(folder)
  return events


def load_json(path: Path) -> dict | list | None:
  """Load JSON file, return None if not found."""
  if not path.exists():
    return None
  return json.loads(path.read_text())


def print_context(console: Console, context: dict) -> None:
  """Pretty-print the SearchContext."""
  console.print("\n[bold cyan]SearchContext:[/bold cyan]")
  console.print(f"  target_event: [yellow]{context.get('target_event')}[/yellow]")
  console.print(f"  target_role: [yellow]{context.get('target_role')}[/yellow]")

  for key in ["target", "father", "mother", "spouse", "spouse_father", "spouse_mother", "child"]:
    person_ctx = context.get(key)
    if person_ctx:
      console.print(f"\n  [bold]{key}:[/bold]")
      if person_ctx.get("names"):
        names_str = ", ".join(f"{n.get('first', '')} {n.get('last', '')}" for n in person_ctx["names"])
        console.print(f"    names: {names_str}")
      if person_ctx.get("birth_dates"):
        dates_str = ", ".join(str(d.get("year", "?")) for d in person_ctx["birth_dates"])
        console.print(f"    birth_dates: {dates_str}")
      if person_ctx.get("death_dates"):
        dates_str = ", ".join(str(d.get("year", "?")) for d in person_ctx["death_dates"])
        console.print(f"    death_dates: {dates_str}")
      if person_ctx.get("marriage_dates"):
        dates_str = ", ".join(str(d.get("year", "?")) for d in person_ctx["marriage_dates"])
        console.print(f"    marriage_dates: {dates_str}")
      if person_ctx.get("places"):
        console.print(f"    places: {', '.join(person_ctx['places'])}")


def print_search_summary(console: Console, search_data: list[dict]) -> None:
  """Print summary of Step 1 search results."""
  console.print("\n[bold cyan]Step 1 - Search Results:[/bold cyan]")

  total_records = 0
  total_passed = 0
  total_rejected = 0

  for entry in search_data:
    total_records += entry.get("total_records", 0)
    passed = len(entry.get("passed_to_step2", []))
    total_passed += passed
    records = entry.get("records", [])
    rejected = sum(1 for r in records if r.get("decision") == "rejected")
    total_rejected += rejected

  console.print(f"  Total queries: {len(search_data)}")
  console.print(f"  Total records: {total_records}")
  console.print(f"  Rejected (Step 1): {total_rejected}")
  console.print(f"  Passed to Step 2: {total_passed}")


def print_validate_summary(console: Console, validate_data: dict) -> None:
  """Print summary of Step 2 validation results."""
  console.print("\n[bold cyan]Step 2 - Validation Results:[/bold cyan]")

  fetched = validate_data.get("fetched", [])
  accepted = [f for f in fetched if f.get("decision") == "accepted"]
  rejected = [f for f in fetched if f.get("decision") == "rejected"]

  console.print(f"  Fetched: {len(fetched)}")
  console.print(f"  Accepted: [green]{len(accepted)}[/green]")
  console.print(f"  Rejected: [red]{len(rejected)}[/red]")
  console.print(f"  Result: [bold]{validate_data.get('result', 'unknown')}[/bold]")

  if validate_data.get("accepted_sources"):
    console.print(f"  Accepted sources: {', '.join(validate_data['accepted_sources'])}")


def find_url_in_search(search_data: list[dict], url: str) -> list[dict]:
  """Find all occurrences of a URL in search data."""
  results = []
  for entry in search_data:
    for record in entry.get("records", []):
      if record.get("url") == url:
        results.append(
          {
            "phase": entry.get("phase"),
            "step": "search",
            "record": record,
          }
        )
  return results


def find_url_in_validate(validate_data: dict, url: str) -> list[dict]:
  """Find all occurrences of a URL in validate data."""
  results = []
  for entry in validate_data.get("fetched", []):
    if entry.get("url") == url:
      results.append(
        {
          "step": "validate",
          "entry": entry,
        }
      )
  return results


def print_url_trace(console: Console, search_data: list[dict], validate_data: dict, url: str) -> None:
  """Print where a URL appears and its decision at each step."""
  console.print(f"\n[bold cyan]URL Trace: {url}[/bold cyan]")

  search_hits = find_url_in_search(search_data, url)
  validate_hits = find_url_in_validate(validate_data, url)

  if not search_hits and not validate_hits:
    console.print("  [yellow]URL not found in debug data[/yellow]")
    return

  for hit in search_hits:
    record = hit["record"]
    decision = record.get("decision", "unknown")
    reason = record.get("reason")
    color = "green" if decision == "pass" else "red"
    console.print(f"\n  [bold]Step 1 (phase {hit['phase']}):[/bold]")
    console.print(f"    personname: {record.get('personname')}")
    console.print(f"    sourcetype: {record.get('sourcetype')}")
    console.print(f"    relationtype: {record.get('relationtype')}")
    console.print(f"    decision: [{color}]{decision}[/{color}]")
    if reason:
      console.print(f"    reason: {reason}")

  for hit in validate_hits:
    entry = hit["entry"]
    decision = entry.get("decision", "unknown")
    reasons = entry.get("reasons", [])
    color = "green" if decision == "accepted" else "red"
    console.print("\n  [bold]Step 2 (validate):[/bold]")
    console.print(f"    decision: [{color}]{decision}[/{color}]")
    if reasons:
      console.print(f"    reasons: {', '.join(reasons)}")
    if entry.get("source"):
      source = entry["source"]
      console.print(f"    source.event_type: {source.get('event_type')}")
      if source.get("event"):
        event = source["event"]
        if event.get("date"):
          d = event["date"]
          date_str = f"{d.get('year', '?')}-{d.get('month', '??'):02d}-{d.get('day', '??'):02d}"
          console.print(f"    source.event.date: {date_str}")
        if event.get("place"):
          console.print(f"    source.event.place: {event['place']}")


def view_person(run_dir: Path, person_id: str, urls: list[str] | None = None) -> None:
  """View debug data for a person in a test run.

  Args:
    run_dir: Path to the test run directory (contains debug/ folder)
    person_id: Person ID to view (e.g., 'person:42' or '42')
    urls: Optional list of URLs to trace through the debug data
  """
  console = Console()
  debug_dir = run_dir / "debug"

  if not debug_dir.exists():
    console.print(f"[red]No debug directory found at {debug_dir}[/red]")
    return

  couple_folder = find_couple_folder(debug_dir, person_id)
  if not couple_folder:
    console.print(f"[red]Could not find couple folder for {person_id}[/red]")
    console.print(f"Available folders: {[f.name for f in debug_dir.iterdir() if f.is_dir()]}")
    return

  console.print(f"[bold]Couple folder: {couple_folder.name}[/bold]")

  event_folders = find_person_events(couple_folder, person_id)
  if not event_folders:
    console.print(f"[yellow]No event folders found for {person_id}[/yellow]")
    return

  for event_folder in event_folders:
    console.print(f"\n{'=' * 60}")
    console.print(f"[bold magenta]{event_folder.name}[/bold magenta]")
    console.print("=" * 60)

    context = load_json(event_folder / "context.json")
    search_data = load_json(event_folder / "search.json")
    validate_data = load_json(event_folder / "validate.json")
    summary = load_json(event_folder / "summary.json")

    if context:
      print_context(console, context)

    if search_data:
      print_search_summary(console, search_data)

    if validate_data:
      print_validate_summary(console, validate_data)

    if summary:
      console.print("\n[bold cyan]Summary:[/bold cyan]")
      console.print(f"  result: [bold]{summary.get('result')}[/bold]")
      if summary.get("accepted_sources"):
        console.print(f"  accepted_sources: {summary['accepted_sources']}")

    # Trace URLs if provided
    if urls and search_data and validate_data:
      for url in urls:
        print_url_trace(console, search_data, validate_data, url)
