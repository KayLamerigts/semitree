import json
from pathlib import Path

import cattrs
from cattrs.strategies import configure_tagged_union

from semitree.core.models import (
  RoleFact,
  Source,
)

converter = cattrs.Converter()

configure_tagged_union(
  RoleFact,
  converter,
  tag_name="fact_type",
  tag_generator=lambda cls: cls.__dataclass_fields__["fact_type"].default.value,
)


def _source_filename(source_id: str) -> str:
  """Convert source_id to safe filename."""
  return source_id.replace(":", "_").replace("/", "_") + ".json"


def write_source(path: Path, source: Source) -> None:
  """Write a single source to the directory."""
  path.mkdir(parents=True, exist_ok=True)
  file_path = path / _source_filename(source.source_id)
  data = converter.unstructure(source)
  file_path.write_text(json.dumps(data, indent=2))


def write(path: Path, sources: tuple[Source, ...] | list[Source]) -> None:
  """Write all sources to the directory (one file per source)."""
  path.mkdir(parents=True, exist_ok=True)
  for source in sources:
    write_source(path, source)


def load(path: Path) -> list[Source]:
  """Load all sources from the directory."""
  sources: list[Source] = []
  if not path.exists():
    return sources
  for file_path in path.glob("*.json"):
    if not file_path.is_file():
      continue
    data = json.loads(file_path.read_text())
    sources.append(converter.structure(data, Source))
  return sources
