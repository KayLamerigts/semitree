from kaytree.graph import querying as graph_querying
from kaytree.graph import traversing as graph_traversing
from kaytree.graph.models import Source


def test_ancestor_couple_bfs(test_sources_main: list[Source]) -> None:
  graph = graph_querying.create_graph(test_sources_main)

  couples: list[tuple[str | None, str | None]] = []
  graph_traversing.ancestor_couple_bfs(graph, "P1", lambda f, m: couples.append((f, m)))

  # BFS order:
  # 1. P1's parents: (P2, P3)
  # 2. P2's parents: (P4, P6), P3's parents: (None, P5) - father unknown
  # 3. P4's parents: (P7, P8), P5's parents: (P9, P10)
  assert len(couples) == 5
  assert couples[0] == ("P2", "P3")
  assert couples[1] == ("P4", "P6")
  assert couples[2] == (None, "P5")
  assert couples[3] == ("P7", "P8")
  assert couples[4] == ("P9", "P10")
