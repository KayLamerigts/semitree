from kaytree.graph import querying as graph_querying
from kaytree.graph.models import SourceRecord


def test_person_names(test_sources_main: list[SourceRecord]) -> None:
  graph = graph_querying.create_graph(test_sources_main)

  assert graph_querying.person_names(graph, "P2") == ["Antoon Hubert Lamerigts", "Antoon Lamerigts"]
  assert graph_querying.person_names(graph, "P4") == ["Adolf Hubert Lamerigts", "Adolf Lamerichs"]


def test_person_parents(test_sources_main: list[SourceRecord]) -> None:
  graph = graph_querying.create_graph(test_sources_main)

  assert graph_querying.person_parents(graph, "P1") == ("P2", "P3")
  assert graph_querying.person_parents(graph, "P2") == ("P4", "P6")
  assert graph_querying.person_parents(graph, "P3") == (None, "P5")  # father unknown
  assert graph_querying.person_parents(graph, "P4") == ("P7", "P8")
  assert graph_querying.person_parents(graph, "P5") == ("P9", "P10")
  assert graph_querying.person_parents(graph, "P7") == (None, None)


def test_person_children(test_sources_main: list[SourceRecord]) -> None:
  graph = graph_querying.create_graph(test_sources_main)

  assert graph_querying.person_children(graph, "P2") == ["P1"]
  assert graph_querying.person_children(graph, "P3") == ["P1"]
  assert graph_querying.person_children(graph, "P4") == ["P2"]
  assert graph_querying.person_children(graph, "P5") == ["P3"]
  assert graph_querying.person_children(graph, "P1") == []


def test_person_child(test_sources_main: list[SourceRecord]) -> None:
  graph = graph_querying.create_graph(test_sources_main)

  assert graph_querying.person_child(graph, "P2") == "P1"
  assert graph_querying.person_child(graph, "P1") is None
