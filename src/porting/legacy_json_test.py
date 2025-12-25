from pathlib import Path

from kaytree.graph.models import (
  BirthDateFact,
  BirthPlaceFact,
  Date,
  EventType,
  NameFact,
  Role,
  Sex,
  SexFact,
)
from porting import legacy_json


def test_convert_birth() -> None:
  data = {
    "type": "birth",
    "subjects": ["FFM"],
    "number": 0,
    "urls": {
      "source": "http://example.com/source",
      "openarchieven": "https://www.openarchieven.nl/rhl:abc123",
    },
    "metadata": {
      "archive": "Regionaal Historisch Centrum Limburg",
      "collection": "Burgerlijke Stand in Limburg",
    },
    "facts": {
      "child_name": "Maria Lucia Sniekers",
      "child_sex": "female",
      "father_name": "Theodoor Hubert Sniekers",
      "mother_name": "Ludovica Steijvers",
      "birth_date": "1881-12-13",
      "birth_place": "Thorn",
    },
  }

  source = legacy_json.convert(data)

  assert source.source_id == "https://www.openarchieven.nl/rhl:abc123"
  assert source.event_type == EventType.BIRTH
  assert source.event_date == Date(1881, 12, 13)
  assert source.event_place == "Thorn"
  assert source.role_map == {Role.CHILD: "FFM"}

  name_facts = [f for f in source.role_facts if isinstance(f, NameFact)]
  assert NameFact(role=Role.CHILD, value="Maria Lucia Sniekers") in name_facts
  assert NameFact(role=Role.FATHER, value="Theodoor Hubert Sniekers") in name_facts
  assert NameFact(role=Role.MOTHER, value="Ludovica Steijvers") in name_facts

  assert SexFact(role=Role.CHILD, value=Sex.FEMALE) in source.role_facts
  assert BirthDateFact(role=Role.CHILD, value=Date(1881, 12, 13)) in source.role_facts
  assert BirthPlaceFact(role=Role.CHILD, value="Thorn") in source.role_facts


def test_load_file(tmp_path: Path) -> None:
  path = tmp_path / "legacy.json"
  path.write_text("""[
    {
      "type": "birth",
      "subjects": ["P1"],
      "number": 0,
      "urls": {"openarchieven": "https://example.com/1"},
      "metadata": {},
      "facts": {"child_name": "Jan", "birth_date": "1900-01-01"}
    }
  ]""")

  sources = legacy_json.load(path)

  assert len(sources) == 1
  assert sources[0].event_type == EventType.BIRTH
  assert sources[0].role_map == {Role.CHILD: "P1"}
