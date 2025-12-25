from kaytree.oa import parsing
from kaytree.oa.api import ShowResult

BIRTH_RESPONSE = {
  "Person": [
    {
      "@pid": "Person1",
      "PersonName": {"PersonNameFirstName": "Maria Lucia", "PersonNameLastName": "Sniekers"},
      "Gender": "Vrouw",
      "BirthDate": {"Year": "1881", "Month": "12", "Day": "13"},
    },
    {
      "@pid": "Person2",
      "PersonName": {"PersonNameFirstName": "Theodoor Hubert", "PersonNameLastName": "Sniekers"},
      "Gender": "Man",
    },
    {
      "@pid": "Person3",
      "PersonName": {"PersonNameFirstName": "Ludovica", "PersonNameLastName": "Steijvers"},
      "Gender": "Vrouw",
    },
  ],
  "Event": {
    "@eid": "Event1",
    "EventType": "Geboorte",
    "EventDate": {"Year": "1881", "Month": "12", "Day": "13"},
    "EventPlace": {"Place": "Thorn"},
  },
  "RelationEP": [
    {"PersonKeyRef": "Person1", "EventKeyRef": "Event1", "RelationType": "Kind"},
    {"PersonKeyRef": "Person2", "EventKeyRef": "Event1", "RelationType": "Vader"},
    {"PersonKeyRef": "Person3", "EventKeyRef": "Event1", "RelationType": "Moeder"},
  ],
  "Source": {
    "SourcePlace": {"Place": "Thorn"},
    "SourceDate": {"Year": "1881", "Month": "12", "Day": "13"},
    "SourceType": "BS Geboorte",
    "SourceReference": {
      "InstitutionName": "Regionaal Historisch Centrum Limburg",
      "Archive": "12.113",
      "Collection": "Burgerlijke Stand in Limburg",
      "RegistryNumber": "7",
      "DocumentNumber": "60",
    },
    "RecordGUID": "{dcc6af7f-c6d3-997b-41d6-e3a21af59d53}",
  },
}

DEATH_RESPONSE = {
  "Person": [
    {
      "@pid": "Person1",
      "PersonName": {"PersonNameFirstName": "Adolf Joannes Lambertus", "PersonNameLastName": "Sniekers"},
      "Gender": "Man",
      "BirthPlace": {"Place": "Thorn"},
    },
    {
      "@pid": "Person2",
      "PersonName": {"PersonNameFirstName": "Joannes Mathias", "PersonNameLastName": "Sniekers"},
      "Gender": "Man",
    },
    {
      "@pid": "Person3",
      "PersonName": {
        "PersonNameFirstName": "Gertrudis Hubertina",
        "PersonNamePrefixLastName": "van",
        "PersonNameLastName": "Geneijgen",
      },
      "Gender": "Vrouw",
    },
  ],
  "Event": {
    "@eid": "Event1",
    "EventType": "Overlijden",
    "EventDate": {"Year": "1912", "Month": "12", "Day": "19"},
    "EventPlace": {"Place": "Thorn"},
  },
  "RelationEP": [
    {"PersonKeyRef": "Person1", "EventKeyRef": "Event1", "RelationType": "Overledene"},
    {"PersonKeyRef": "Person2", "EventKeyRef": "Event1", "RelationType": "Vader"},
    {"PersonKeyRef": "Person3", "EventKeyRef": "Event1", "RelationType": "Moeder"},
  ],
  "Source": {
    "SourcePlace": {"Place": "Thorn"},
    "SourceDate": {"Year": "1912", "Month": "12", "Day": "19"},
    "SourceType": "BS Overlijden",
    "SourceReference": {
      "InstitutionName": "Regionaal Historisch Centrum Limburg",
      "Archive": "12.113",
      "Collection": "Burgerlijke Stand in Limburg",
      "RegistryNumber": "22",
      "DocumentNumber": "24",
    },
    "RecordGUID": "{fcf3debb-c42d-c858-f753-6f6118c2e1bf}",
  },
}

MARRIAGE_RESPONSE = {
  "Person": [
    {
      "@pid": "Person1",
      "PersonName": {"PersonNameFirstName": "Jakob Hendrik", "PersonNameLastName": "Snijckers"},
      "Gender": "Man",
      "Age": {"PersonAgeYears": "36"},
      "BirthDate": {"Year": "1811", "Month": "1", "Day": "3"},
      "BirthPlace": {"Place": "Thorn"},
      "Profession": "arbeider",
    },
    {
      "@pid": "Person2",
      "PersonName": {"PersonNameFirstName": "Joanna Catharina Hubertina", "PersonNameLastName": "Stephanie"},
      "Gender": "Vrouw",
      "Age": {"PersonAgeYears": "21"},
      "BirthDate": {"Year": "1825", "Month": "11", "Day": "2"},
      "BirthPlace": {"Place": "Thorn"},
      "Profession": "zonder beroep",
    },
    {
      "@pid": "Person3",
      "PersonName": {"PersonNameFirstName": "Theodorus", "PersonNameLastName": "Snijckers"},
      "Gender": "Man",
    },
    {
      "@pid": "Person4",
      "PersonName": {
        "PersonNameFirstName": "Helena",
        "PersonNamePrefixLastName": "van de",
        "PersonNameLastName": "Schoor",
      },
      "Gender": "Vrouw",
    },
    {
      "@pid": "Person5",
      "PersonName": {"PersonNameFirstName": "Mathias", "PersonNameLastName": "Stephanie"},
      "Gender": "Man",
    },
    {
      "@pid": "Person6",
      "PersonName": {"PersonNameFirstName": "Rosalia", "PersonNameLastName": "Lamerichs"},
      "Gender": "Vrouw",
    },
  ],
  "Event": {
    "@eid": "Event1",
    "EventType": "Huwelijk",
    "EventDate": {"Year": "1846", "Month": "10", "Day": "7"},
    "EventPlace": {"Place": "Thorn"},
  },
  "RelationEP": [
    {"PersonKeyRef": "Person1", "EventKeyRef": "Event1", "RelationType": "Bruidegom"},
    {"PersonKeyRef": "Person2", "EventKeyRef": "Event1", "RelationType": "Bruid"},
    {"PersonKeyRef": "Person3", "EventKeyRef": "Event1", "RelationType": "Vader van de bruidegom"},
    {"PersonKeyRef": "Person4", "EventKeyRef": "Event1", "RelationType": "Moeder van de bruidegom"},
    {"PersonKeyRef": "Person5", "EventKeyRef": "Event1", "RelationType": "Vader van de bruid"},
    {"PersonKeyRef": "Person6", "EventKeyRef": "Event1", "RelationType": "Moeder van de bruid"},
  ],
  "Source": {
    "SourcePlace": {"Place": "Thorn"},
    "SourceDate": {"Year": "1846", "Month": "10", "Day": "7"},
    "SourceType": "BS Huwelijk",
    "SourceReference": {
      "InstitutionName": "Regionaal Historisch Centrum Limburg",
      "Archive": "12.113",
      "Collection": "Burgerlijke Stand in Limburg",
      "RegistryNumber": "16",
      "DocumentNumber": "10",
    },
    "RecordGUID": "{afbeb46e-9ac5-12c6-bc0c-fccfc4dc6113}",
  },
}


def test_parse_birth() -> None:
  result = ShowResult(
    record=BIRTH_RESPONSE,
    url="https://api.openarchieven.nl/1.1/records/show.json?archive=rhl&identifier=dcc6af7f-c6d3-997b-41d6-e3a21af59d53",
    params={"archive": "rhl", "identifier": "dcc6af7f-c6d3-997b-41d6-e3a21af59d53"},
  )
  source = parsing.to_source(result)

  assert source.source_id == "rhl:dcc6af7f-c6d3-997b-41d6-e3a21af59d53"
  assert source.event_type.value == "birth"
  assert source.event_place == "Thorn"
  assert source.event_date.year == 1881
  assert source.event_date.month == 12
  assert source.event_date.day == 13


def test_parse_death() -> None:
  result = ShowResult(
    record=DEATH_RESPONSE,
    url="https://api.openarchieven.nl/1.1/records/show.json?archive=rhl&identifier=fcf3debb-c42d-c858-f753-6f6118c2e1bf",
    params={"archive": "rhl", "identifier": "fcf3debb-c42d-c858-f753-6f6118c2e1bf"},
  )
  source = parsing.to_source(result)

  assert source.source_id == "rhl:fcf3debb-c42d-c858-f753-6f6118c2e1bf"
  assert source.event_type.value == "death"
  assert source.event_place == "Thorn"
  assert source.event_date.year == 1912


def test_parse_marriage() -> None:
  result = ShowResult(
    record=MARRIAGE_RESPONSE,
    url="https://api.openarchieven.nl/1.1/records/show.json?archive=rhl&identifier=afbeb46e-9ac5-12c6-bc0c-fccfc4dc6113",
    params={"archive": "rhl", "identifier": "afbeb46e-9ac5-12c6-bc0c-fccfc4dc6113"},
  )
  source = parsing.to_source(result)

  assert source.source_id == "rhl:afbeb46e-9ac5-12c6-bc0c-fccfc4dc6113"
  assert source.event_type.value == "marriage"
  assert source.event_place == "Thorn"
  assert source.event_date.year == 1846
