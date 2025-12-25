from pathlib import Path

from kaytree.graph import source_storage
from kaytree.graph.models import SourceRecord


def test_write_and_load(test_sources_main: list[SourceRecord], tmp_path: Path) -> None:
  path = tmp_path / "sources"

  source_storage.write(path, test_sources_main)
  loaded = source_storage.load(path)

  # Order may differ due to glob, so compare as sets by source_id
  assert {s.source_id for s in loaded} == {s.source_id for s in test_sources_main}
  assert len(loaded) == len(test_sources_main)


def test_write_source(test_sources_main: list[SourceRecord], tmp_path: Path) -> None:
  path = tmp_path / "sources"

  source_storage.write_source(path, test_sources_main[0])
  loaded = source_storage.load(path)

  assert len(loaded) == 1
  assert loaded[0] == test_sources_main[0]
