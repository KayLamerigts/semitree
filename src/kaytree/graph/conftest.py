import pytest

from kaytree.graph.models import (
  AgeYearsFact,
  Date,
  DeathDateFact,
  EventType,
  NameFact,
  OccupationFact,
  Role,
  SourceRecord,
)


@pytest.fixture
def test_sources_main() -> list[SourceRecord]:
  """
  Family tree (P5's father is unknown):

      P7 == P8               P9 == P10
         |                      |
        P4 ===== P6            P5  (father unknown)
             |                  |
            P2 =========== P3 ==
                    |
                   P1 ===== P11
                        |
                     (children)

  P1  = Jan Lamerigts (reference)
  P2  = Antoon Lamerigts (father)
  P3  = Gertrudis Sentjens (mother)
  P4  = Adolf Lamerichs (grandfather)
  P5  = Anna Bakkers (grandmother, father unknown)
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
      event_date=Date(1962, 3, 2),
      event_place="Tilburg",
      role_map={
        Role.CHILD: "P1",
        Role.FATHER: "P2",
        Role.MOTHER: "P3",
      },
      role_facts=[
        NameFact(role=Role.CHILD, value="Jan Lamerigts"),
        NameFact(role=Role.FATHER, value="Antoon Lamerigts"),
        NameFact(role=Role.MOTHER, value="Gertrudis Sentjens"),
      ],
    ),
    # Marriage of P1
    SourceRecord(
      source_id="S1",
      event_type=EventType.MARRIAGE,
      urls={"openarchieven": "https://example.com/s1"},
      metadata={},
      event_date=Date(1990, 6, 12),
      event_place="Eindhoven",
      role_map={
        Role.GROOM: "P1",
        Role.BRIDE: "P11",
        Role.GROOM_FATHER: "P2",
        Role.GROOM_MOTHER: "P3",
      },
      role_facts=[
        NameFact(role=Role.GROOM, value="Jan Lamerigts"),
        NameFact(role=Role.BRIDE, value="Maria Smits"),
        NameFact(role=Role.GROOM_FATHER, value="Antoon Lamerigts"),
        AgeYearsFact(role=Role.GROOM_FATHER, value=50),
        NameFact(role=Role.GROOM_MOTHER, value="Gertrudis Sentjens"),
        AgeYearsFact(role=Role.GROOM_MOTHER, value=48),
      ],
    ),
    # Birth of P2 (P1's father)
    SourceRecord(
      source_id="S2",
      event_type=EventType.BIRTH,
      urls={"openarchieven": "https://example.com/s2"},
      metadata={},
      event_date=Date(1939, 8, 21),
      event_place="Thorn",
      role_map={
        Role.CHILD: "P2",
        Role.FATHER: "P4",
        Role.MOTHER: "P6",
      },
      role_facts=[
        NameFact(role=Role.CHILD, value="Antoon Hubert Lamerigts"),
        NameFact(role=Role.FATHER, value="Adolf Lamerichs"),
        NameFact(role=Role.MOTHER, value="Maria Lucia Sniekers"),
        OccupationFact(role=Role.FATHER, value="Bakker"),
      ],
    ),
    # Death of P2
    SourceRecord(
      source_id="S3",
      event_type=EventType.DEATH,
      urls={"openarchieven": "https://example.com/s3"},
      metadata={},
      event_date=Date(2010, 1, 5),
      event_place="Roermond",
      role_map={
        Role.DECEASED: "P2",
        Role.FATHER: "P4",
        Role.MOTHER: "P6",
      },
      role_facts=[
        NameFact(role=Role.DECEASED, value="Antoon Hubert Lamerigts"),
        NameFact(role=Role.FATHER, value="Adolf Lamerichs"),
        NameFact(role=Role.MOTHER, value="Maria Lucia Sniekers"),
      ],
    ),
    # Death of P3 (P1's mother)
    SourceRecord(
      source_id="S4",
      event_type=EventType.DEATH,
      urls={"openarchieven": "https://example.com/s4"},
      metadata={},
      event_date=Date(2005, 9, 2),
      event_place="Maastricht",
      role_map={
        Role.DECEASED: "P3",
      },
      role_facts=[
        NameFact(role=Role.DECEASED, value="Gertrudis Sentjens"),
        DeathDateFact(role=Role.DECEASED, value=Date(2005, 9, 2)),
      ],
    ),
    # Birth of P4 (P2's father), different name spelling
    SourceRecord(
      source_id="S5",
      event_type=EventType.BIRTH,
      urls={"openarchieven": "https://example.com/s5"},
      metadata={},
      event_date=Date(1910, 1, 11),
      event_place="Thorn",
      role_map={
        Role.CHILD: "P4",
        Role.FATHER: "P7",
        Role.MOTHER: "P8",
      },
      role_facts=[
        NameFact(role=Role.CHILD, value="Adolf Hubert Lamerigts"),
      ],
    ),
    # Birth of P3 (P1's mother) - father unknown
    SourceRecord(
      source_id="S6",
      event_type=EventType.BIRTH,
      urls={"openarchieven": "https://example.com/s6"},
      metadata={},
      event_date=Date(1942, 5, 10),
      event_place="Maastricht",
      role_map={
        Role.CHILD: "P3",
        Role.MOTHER: "P5",
      },
      role_facts=[
        NameFact(role=Role.CHILD, value="Gertrudis Sentjens"),
        NameFact(role=Role.MOTHER, value="Anna Bakkers"),
      ],
    ),
    # Birth of P5 (P3's mother)
    SourceRecord(
      source_id="S7",
      event_type=EventType.BIRTH,
      urls={"openarchieven": "https://example.com/s7"},
      metadata={},
      event_date=Date(1920, 7, 3),
      event_place="Heerlen",
      role_map={
        Role.CHILD: "P5",
        Role.FATHER: "P9",
        Role.MOTHER: "P10",
      },
      role_facts=[
        NameFact(role=Role.CHILD, value="Anna Bakkers"),
        NameFact(role=Role.FATHER, value="Hendrik Bakkers"),
        NameFact(role=Role.MOTHER, value="Elisabeth Jansen"),
      ],
    ),
  ]
