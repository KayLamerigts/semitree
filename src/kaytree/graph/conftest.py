import pytest

from kaytree.graph.models import (
  AgeYearsFact,
  Date,
  DatePlace,
  EventType,
  Name,
  NameFact,
  ProfessionFact,
  Role,
  SourceRecord,
)


@pytest.fixture
def test_sources_main() -> list[SourceRecord]:
  """
  Family tree:

  P1
  ├── P2
  │   ├── P4
  │   │   ├── P7
  │   │   └── P8
  │   └── P6
  └── P3
      ├── ? (father unknown)
      └── P5
          ├── P9
          └── P10

  P1  = Jan Lamerigts (reference, spouse P11)
  P2  = Antoon Lamerigts (father)
  P3  = Gertrudis van den Berg (mother, prefix "van den")
  P4  = Adolf Lamerichs (grandfather)
  P5  = Anna Maria van de Kerkhof (grandmother, second + prefix)
  P6  = Maria Lucia Sniekers (grandmother)
  P7  = Adolf Sr (great-grandfather)
  P8  = Maria Sr (great-grandmother)
  P9  = Hendrik Bakkers (great-grandfather)
  P10 = Elisabeth Jansen (great-grandmother)
  P11 = Maria Smits (wife)
  """
  return [
    # Birth of P1 (reference person)
    SourceRecord(
      source_id="S0",
      event_type=EventType.BIRTH,
      urls={"openarchieven": "https://example.com/s0"},
      metadata={},
      event=DatePlace(date=Date(1962, 3, 2), place="Tilburg"),
      role_map={
        Role.CHILD: "P1",
        Role.FATHER: "P2",
        Role.MOTHER: "P3",
      },
      role_facts=[
        NameFact(role=Role.CHILD, value=Name(first="Jan", last="Lamerigts")),
        NameFact(role=Role.FATHER, value=Name(first="Antoon", last="Lamerigts")),
        NameFact(role=Role.MOTHER, value=Name(first="Gertrudis", prefix="van den", last="Berg")),
      ],
    ),
    # Marriage of P1
    SourceRecord(
      source_id="S1",
      event_type=EventType.MARRIAGE,
      urls={"openarchieven": "https://example.com/s1"},
      metadata={},
      event=DatePlace(date=Date(1990, 6, 12), place="Eindhoven"),
      role_map={
        Role.HUSBAND: "P1",
        Role.WIFE: "P11",
        Role.HUSBAND_FATHER: "P2",
        Role.HUSBAND_MOTHER: "P3",
      },
      role_facts=[
        NameFact(role=Role.HUSBAND, value=Name(first="Jan", last="Lamerigts")),
        NameFact(role=Role.WIFE, value=Name(first="Maria", last="Smits")),
        NameFact(role=Role.HUSBAND_FATHER, value=Name(first="Antoon", last="Lamerigts")),
        AgeYearsFact(role=Role.HUSBAND_FATHER, value=50),
        NameFact(role=Role.HUSBAND_MOTHER, value=Name(first="Gertrudis", prefix="van den", last="Berg")),
        AgeYearsFact(role=Role.HUSBAND_MOTHER, value=48),
      ],
    ),
    # Birth of P2 (P1's father)
    SourceRecord(
      source_id="S2",
      event_type=EventType.BIRTH,
      urls={"openarchieven": "https://example.com/s2"},
      metadata={},
      event=DatePlace(date=Date(1939, 8, 21), place="Thorn"),
      role_map={
        Role.CHILD: "P2",
        Role.FATHER: "P4",
        Role.MOTHER: "P6",
      },
      role_facts=[
        NameFact(role=Role.CHILD, value=Name(first="Antoon", second="Hubert", last="Lamerigts")),
        NameFact(role=Role.FATHER, value=Name(first="Adolf", last="Lamerichs")),
        NameFact(role=Role.MOTHER, value=Name(first="Maria", second="Lucia", last="Sniekers")),
        ProfessionFact(role=Role.FATHER, value="Bakker"),
      ],
    ),
    # Death of P2
    SourceRecord(
      source_id="S3",
      event_type=EventType.DEATH,
      urls={"openarchieven": "https://example.com/s3"},
      metadata={},
      event=DatePlace(date=Date(2010, 1, 5), place="Roermond"),
      role_map={
        Role.DECEASED: "P2",
        Role.FATHER: "P4",
        Role.MOTHER: "P6",
      },
      role_facts=[
        NameFact(role=Role.DECEASED, value=Name(first="Antoon", second="Hubert", last="Lamerigts")),
        NameFact(role=Role.FATHER, value=Name(first="Adolf", last="Lamerichs")),
        NameFact(role=Role.MOTHER, value=Name(first="Maria", second="Lucia", last="Sniekers")),
      ],
    ),
    # Death of P3 (P1's mother)
    SourceRecord(
      source_id="S4",
      event_type=EventType.DEATH,
      urls={"openarchieven": "https://example.com/s4"},
      metadata={},
      event=DatePlace(date=Date(2005, 9, 2), place="Maastricht"),
      role_map={
        Role.DECEASED: "P3",
      },
      role_facts=[
        NameFact(role=Role.DECEASED, value=Name(first="Gertrudis", prefix="van den", last="Berg")),
      ],
    ),
    # Birth of P4 (P2's father), different name spelling
    SourceRecord(
      source_id="S5",
      event_type=EventType.BIRTH,
      urls={"openarchieven": "https://example.com/s5"},
      metadata={},
      event=DatePlace(date=Date(1910, 1, 11), place="Thorn"),
      role_map={
        Role.CHILD: "P4",
        Role.FATHER: "P7",
        Role.MOTHER: "P8",
      },
      role_facts=[
        NameFact(role=Role.CHILD, value=Name(first="Adolf", second="Hubert", last="Lamerigts")),
      ],
    ),
    # Birth of P3 (P1's mother) - father unknown
    SourceRecord(
      source_id="S6",
      event_type=EventType.BIRTH,
      urls={"openarchieven": "https://example.com/s6"},
      metadata={},
      event=DatePlace(date=Date(1942, 5, 10), place="Maastricht"),
      role_map={
        Role.CHILD: "P3",
        Role.MOTHER: "P5",
      },
      role_facts=[
        NameFact(role=Role.CHILD, value=Name(first="Gertrudis", prefix="van den", last="Berg")),
        NameFact(role=Role.MOTHER, value=Name(first="Anna", second="Maria", prefix="van de", last="Kerkhof")),
      ],
    ),
    # Birth of P5 (P3's mother)
    SourceRecord(
      source_id="S7",
      event_type=EventType.BIRTH,
      urls={"openarchieven": "https://example.com/s7"},
      metadata={},
      event=DatePlace(date=Date(1920, 7, 3), place="Heerlen"),
      role_map={
        Role.CHILD: "P5",
        Role.FATHER: "P9",
        Role.MOTHER: "P10",
      },
      role_facts=[
        NameFact(role=Role.CHILD, value=Name(first="Anna", second="Maria", prefix="van de", last="Kerkhof")),
        NameFact(role=Role.FATHER, value=Name(first="Hendrik", last="Bakkers")),
        NameFact(role=Role.MOTHER, value=Name(first="Elisabeth", last="Jansen")),
      ],
    ),
  ]
