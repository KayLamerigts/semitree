from pathlib import Path

from kaytree.graph import source_storage
from kaytree.graph.models import SourceRecord


def test_write_and_load(test_sources_main: list[SourceRecord], tmp_path: Path) -> None:
  path = tmp_path / "sources.json"

  source_storage.write(path, test_sources_main)
  loaded = source_storage.load(path)

  assert loaded == test_sources_main
