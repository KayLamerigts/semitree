import dataclasses

import pytest

from kaytree.graph import querying as graph_querying
from kaytree.graph.models import SourceRecord


def test_person_names(test_sources_main: list[SourceRecord]) -> None:
  graph = graph_querying.create_graph(test_sources_main)

  def names(person_id: str) -> list[str]:
    return [str(n) for n in graph_querying.person_names(graph, person_id)]

  # P2 has two name variants (with and without second name)
  assert names("P2") == ["Antoon Hubert Lamerigts", "Antoon Lamerigts"]
  # P4 has two name variants (different spellings)
  assert names("P4") == ["Adolf Hubert Lamerigts", "Adolf Lamerichs"]
  # P3 has prefix
  assert names("P3") == ["Gertrudis van den Berg"]
  # P5 has second + prefix
  assert names("P5") == ["Anna Maria van de Kerkhof"]


def test_father_map(test_sources_main: list[SourceRecord]) -> None:
  graph = graph_querying.create_graph(test_sources_main)

  assert graph.father_map.get("P1") == "P2"
  assert graph.father_map.get("P2") == "P4"
  assert graph.father_map.get("P3") is None  # father unknown
  assert graph.father_map.get("P4") == "P7"
  assert graph.father_map.get("P5") == "P9"
  assert graph.father_map.get("P7") is None


def test_mother_map(test_sources_main: list[SourceRecord]) -> None:
  graph = graph_querying.create_graph(test_sources_main)

  assert graph.mother_map.get("P1") == "P3"
  assert graph.mother_map.get("P2") == "P6"
  assert graph.mother_map.get("P3") == "P5"
  assert graph.mother_map.get("P4") == "P8"
  assert graph.mother_map.get("P5") == "P10"
  assert graph.mother_map.get("P7") is None


def test_child_map(test_sources_main: list[SourceRecord]) -> None:
  graph = graph_querying.create_graph(test_sources_main)

  assert graph.child_map.get("P2") == "P1"
  assert graph.child_map.get("P3") == "P1"
  assert graph.child_map.get("P4") == "P2"
  assert graph.child_map.get("P5") == "P3"
  assert graph.child_map.get("P1") is None


def test_spouse_map(test_sources_main: list[SourceRecord]) -> None:
  graph = graph_querying.create_graph(test_sources_main)

  assert graph.spouse_map.get("P1") == "P11"
  assert graph.spouse_map.get("P11") == "P1"
  assert graph.spouse_map.get("P2") is None


def test_graph_immutable(test_sources_main: list[SourceRecord]) -> None:
  graph = graph_querying.create_graph(test_sources_main)

  # Cannot reassign attributes (frozen dataclass)
  with pytest.raises(dataclasses.FrozenInstanceError):
    graph.sources = ()

  with pytest.raises(dataclasses.FrozenInstanceError):
    graph.father_map = {}

  # Cannot modify frozendicts
  with pytest.raises(TypeError):
    graph.father_map["P1"] = "X"

  with pytest.raises(TypeError):
    graph.source_map["P1"] = ()

  # sources is a tuple (immutable, no append/extend methods)
  assert not hasattr(graph.sources, "append")
