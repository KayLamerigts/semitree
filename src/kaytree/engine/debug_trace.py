"""Debug trace writer for search debugging.

Folder structure:
  debug/{father_num}_{mother_num}/
    {person_num}_{event_type}_{attempt}/
      context.json     # SearchContext
      search.json      # Step 1: search results + name-based rejections
      validate.json    # Step 2: fetched records + validation results
      summary.json     # Final result
"""

import json
import shutil
from pathlib import Path
from typing import Any

from kaytree.graph.source_storage import converter


def should_debug(debug_ids: list[str] | None, person_id: str) -> bool:
  """Check if this person should be debugged. None means all."""
  if debug_ids is None:
    return True
  return person_id in debug_ids


def _extract_num(person_id: str | None) -> str:
  """Extract the numeric part from a person ID, or 'none' if None.

  Examples:
    'person:42' -> '42'
    'init:FF' -> 'init_FF'
    None -> 'none'
  """
  if person_id is None:
    return "none"
  # Strip common prefixes and sanitize
  if person_id.startswith("person:"):
    return person_id[7:]
  # For other IDs like init:FF, replace : with _
  return person_id.replace(":", "_").replace("/", "_")


def _get_couple_folder_name(father_id: str | None, mother_id: str | None) -> str:
  """Get the couple folder name."""
  father_num = _extract_num(father_id)
  mother_num = _extract_num(mother_id)
  return f"{father_num}_{mother_num}"


def _find_and_rename_couple_folder(
  output_dir: Path,
  father_id: str | None,
  mother_id: str | None,
) -> Path:
  """Find or create the couple folder, renaming if a parent became known.

  If we have father=10, mother=12, check for:
    - 10_none -> rename to 10_12
    - none_12 -> rename to 10_12

  Returns the couple folder path.
  """
  debug_base = output_dir / "debug"
  debug_base.mkdir(parents=True, exist_ok=True)

  target_name = _get_couple_folder_name(father_id, mother_id)
  target_path = debug_base / target_name

  # If target already exists, use it
  if target_path.exists():
    return target_path

  father_num = _extract_num(father_id)
  mother_num = _extract_num(mother_id)

  # Check for folders that need renaming
  # Case 1: We now know the mother (was none before)
  if mother_id is not None:
    old_path = debug_base / f"{father_num}_none"
    if old_path.exists():
      shutil.move(str(old_path), str(target_path))
      return target_path

  # Case 2: We now know the father (was none before)
  if father_id is not None:
    old_path = debug_base / f"none_{mother_num}"
    if old_path.exists():
      shutil.move(str(old_path), str(target_path))
      return target_path

  # No existing folder found, create new one
  target_path.mkdir(parents=True, exist_ok=True)
  return target_path


def get_debug_dir(
  output_dir: Path,
  father_id: str | None,
  mother_id: str | None,
  person_id: str,
  event_type: str,
) -> Path:
  """Get next debug directory for a person/event within a couple folder.

  Structure: debug/{father}_{mother}/{person}_{event}_{attempt}/
  """
  couple_folder = _find_and_rename_couple_folder(output_dir, father_id, mother_id)

  person_num = _extract_num(person_id)
  base = couple_folder / f"{person_num}_{event_type}"

  # Find next attempt number
  existing = list(couple_folder.glob(f"{person_num}_{event_type}_*"))
  attempt = len(existing)

  debug_dir = couple_folder / f"{person_num}_{event_type}_{attempt:03d}"
  debug_dir.mkdir(parents=True, exist_ok=True)
  return debug_dir


def write_json(path: Path, data: Any) -> None:
  """Write data to JSON file using cattrs converter."""
  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text(json.dumps(converter.unstructure(data), indent=2))


def write_context(debug_dir: Path, context: Any) -> None:
  """Write the SearchContext."""
  write_json(debug_dir / "context.json", context)


def write_search(debug_dir: Path, search_data: list[dict]) -> None:
  """Write Step 1 search results.

  Each entry in search_data is a query with:
    - phase: int
    - params: dict (name, record_type, event_type, relation_type, year_start, year_end)
    - search_urls: list[str]
    - total_records: int
    - records: list[dict] (record_id, url, personname, sourcetype, relationtype, decision, reason)
    - passed_to_step2: list[str]
  """
  write_json(debug_dir / "search.json", search_data)


def write_validate(debug_dir: Path, validate_data: dict) -> None:
  """Write Step 2 validation results.

  validate_data contains:
    - fetched: list[dict] (record_id, url, source, decision, reasons)
    - result: "nothing" | "accepted" | "conflicting"
    - accepted_sources: list[str]
    - conflict_resolution: null | dict
  """
  write_json(debug_dir / "validate.json", validate_data)


def write_summary(debug_dir: Path, result: str, accepted_sources: list[str]) -> None:
  """Write the summary."""
  write_json(debug_dir / "summary.json", {"result": result, "accepted_sources": accepted_sources})


def write_trace(
  debug_dir: Path,
  context: Any,
  search_data: list[dict],
  validate_data: dict,
  result: str,
  accepted_sources: list[str],
) -> None:
  """Write complete debug trace (all files)."""
  write_context(debug_dir, context)
  write_search(debug_dir, search_data)
  write_validate(debug_dir, validate_data)
  write_summary(debug_dir, result, accepted_sources)
