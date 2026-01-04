from kaytree.graph import querying as graph_querying
from kaytree.graph import traversing as graph_traversing
from kaytree.graph.models import (
  Date,
  DatePlace,
  EventType,
  Name,
  NameFact,
  Role,
  Source,
  SourceOrigin,
)


def test_ancestor_couple_bfs(test_sources_main: list[Source]) -> None:
  graph = graph_querying.create_graph(test_sources_main)

  couples: list[tuple[str | None, str | None]] = []
  graph_traversing.ancestor_couple_bfs(graph, ["P1"], lambda f, m: couples.append((f, m)))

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


def test_ancestor_couple_bfs_with_should_search_parents_filter() -> None:
  """Test that should_search_parents filter stops BFS for death-only persons.

  Family tree:
    P1 (has birth) → P2 (has death only) → P3 (has birth)
                                         → P4 (has birth)

  With filter: P2's parents (P3, P4) should NOT be added to queue because
  P2 only has a death record.
  """
  sources = [
    # Birth of P1 (reference person)
    Source(
      source_id="S1",
      event_type=EventType.BIRTH,
      urls={"openarchieven": "https://example.com/s1"},
      metadata={},
      origin=SourceOrigin.API,
      event=DatePlace(date=Date(1900, 1, 1), place="Test"),
      role_map={
        Role.CHILD: "P1",
        Role.FATHER: "P2",
        Role.MOTHER: "P2m",
      },
      role_facts=[
        NameFact(role=Role.CHILD, value=Name(first="Child", last="One")),
        NameFact(role=Role.FATHER, value=Name(first="Father", last="Two")),
      ],
    ),
    # Death of P2 (P1's father) - ONLY death, no birth
    Source(
      source_id="S2",
      event_type=EventType.DEATH,
      urls={"openarchieven": "https://example.com/s2"},
      metadata={},
      origin=SourceOrigin.API,
      event=DatePlace(date=Date(1950, 1, 1), place="Test"),
      role_map={
        Role.DECEASED: "P2",
        Role.FATHER: "P3",
        Role.MOTHER: "P4",
      },
      role_facts=[
        NameFact(role=Role.DECEASED, value=Name(first="Father", last="Two")),
        NameFact(role=Role.FATHER, value=Name(first="GrandFather", last="Three")),
        NameFact(role=Role.MOTHER, value=Name(first="GrandMother", last="Four")),
      ],
    ),
    # Birth of P3 (P2's father) - if we reach this, P3 would have parents searched
    Source(
      source_id="S3",
      event_type=EventType.BIRTH,
      urls={"openarchieven": "https://example.com/s3"},
      metadata={},
      origin=SourceOrigin.API,
      event=DatePlace(date=Date(1870, 1, 1), place="Test"),
      role_map={
        Role.CHILD: "P3",
        Role.FATHER: "P5",
        Role.MOTHER: "P6",
      },
      role_facts=[
        NameFact(role=Role.CHILD, value=Name(first="GrandFather", last="Three")),
      ],
    ),
  ]

  graph = graph_querying.create_graph(sources)

  # Define a filter that only allows searching parents of persons with birth/marriage
  def has_birth_or_marriage(person_id: str) -> bool:
    for source in graph.source_map.get(person_id, ()):
      if source.origin != SourceOrigin.API:
        continue
      if source.event_type == EventType.BIRTH:
        person_roles = {role for role, pid in source.role_map.items() if pid == person_id}
        if Role.CHILD in person_roles:
          return True
      elif source.event_type == EventType.MARRIAGE:
        person_roles = {role for role, pid in source.role_map.items() if pid == person_id}
        if Role.HUSBAND in person_roles or Role.WIFE in person_roles:
          return True
    return False

  couples: list[tuple[str | None, str | None]] = []

  # With filter
  graph_traversing.ancestor_couple_bfs(
    graph, ["P1"], lambda f, m: couples.append((f, m)), should_search_parents=has_birth_or_marriage
  )

  # Only P1's parents should be processed because P2 has death-only (no birth/marriage)
  # P2's parents (P3, P4) should NOT be added to the queue
  assert len(couples) == 1
  assert couples[0] == ("P2", "P2m")


def test_ancestor_couple_bfs_without_filter() -> None:
  """Test that without filter, all ancestors are searched (original behavior)."""
  sources = [
    Source(
      source_id="S1",
      event_type=EventType.BIRTH,
      urls={"openarchieven": "https://example.com/s1"},
      metadata={},
      event=DatePlace(date=Date(1900, 1, 1), place="Test"),
      role_map={
        Role.CHILD: "P1",
        Role.FATHER: "P2",
        Role.MOTHER: "P2m",
      },
      role_facts=[],
    ),
    Source(
      source_id="S2",
      event_type=EventType.DEATH,
      urls={"openarchieven": "https://example.com/s2"},
      metadata={},
      event=DatePlace(date=Date(1950, 1, 1), place="Test"),
      role_map={
        Role.DECEASED: "P2",
        Role.FATHER: "P3",
        Role.MOTHER: "P4",
      },
      role_facts=[],
    ),
  ]

  graph = graph_querying.create_graph(sources)
  couples: list[tuple[str | None, str | None]] = []

  # Without filter - should process all couples
  graph_traversing.ancestor_couple_bfs(graph, ["P1"], lambda f, m: couples.append((f, m)))

  # Both P1's parents AND P2's parents should be processed
  assert len(couples) == 2
  assert couples[0] == ("P2", "P2m")
  assert couples[1] == ("P3", "P4")
