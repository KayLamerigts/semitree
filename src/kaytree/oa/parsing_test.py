"""Comprehensive tests for OpenArchieven API parsing using real API response fixtures."""

import json
from pathlib import Path

from kaytree.graph.models import (
    AgeYearsFact,
    BirthFact,
    Date,
    DatePlace,
    EventType,
    Name,
    NameFact,
    ProfessionFact,
    ResidenceFact,
    Role,
    Sex,
    SexFact,
)
from kaytree.oa import parsing

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> str:
    with open(FIXTURES_DIR / name) as f:
        return f.read()


class TestBirthRecord:
    """Test parsing of FFF_birth_0.json - simple birth with parents."""

    def setup_method(self):
        response = load_fixture("FFF_birth_0.json")
        self.source = parsing.to_source("rhl", "6551ff53-2d47-13ba-4f09-41fe920dbac2", "http://api", response)

    def test_basic_fields(self):
        assert self.source.source_id == "rhl:6551ff53-2d47-13ba-4f09-41fe920dbac2"
        assert self.source.event_type == EventType.BIRTH
        assert self.source.event == DatePlace(date=Date(year=1879, month=1, day=11), place="Thorn")

    def test_role_map_has_all_persons(self):
        assert Role.CHILD in self.source.role_map
        assert Role.FATHER in self.source.role_map
        assert Role.MOTHER in self.source.role_map
        assert len(self.source.role_map) == 3

    def test_child_facts(self):
        assert NameFact(role=Role.CHILD, value=Name(first="Adolf", second="Hubert", last="Lamerigts")) in self.source.role_facts
        assert SexFact(role=Role.CHILD, value=Sex.MALE) in self.source.role_facts
        assert BirthFact(role=Role.CHILD, value=DatePlace(date=Date(year=1879, month=1, day=11), place=None)) in self.source.role_facts

    def test_father_facts(self):
        assert NameFact(role=Role.FATHER, value=Name(first="Antoon", second="Hubert", last="Lamerigts")) in self.source.role_facts
        assert SexFact(role=Role.FATHER, value=Sex.MALE) in self.source.role_facts

    def test_mother_facts(self):
        assert NameFact(role=Role.MOTHER, value=Name(first="Gertrudis", second="Hubertina", last="Sentjens")) in self.source.role_facts
        assert SexFact(role=Role.MOTHER, value=Sex.FEMALE) in self.source.role_facts

    def test_metadata(self):
        assert self.source.metadata["institution"] == "Regionaal Historisch Centrum Limburg"
        assert self.source.metadata["archive"] == "12.113"
        assert self.source.metadata["collection"] == "Burgerlijke Stand in Limburg"
        assert self.source.metadata["registry_number"] == "7"
        assert self.source.metadata["document_number"] == "2"
        assert self.source.metadata["source_type"] == "BS Geboorte"
        assert self.source.metadata["source_place"] == "Thorn"


class TestDeathWithPartner:
    """Test parsing of FFF_death_0.json - death with Partner relation."""

    def setup_method(self):
        response = load_fixture("FFF_death_0.json")
        self.source = parsing.to_source("rhl", "a24fa9b9-23b9-0f25-03b8-1d59c50669f2", "http://api", response)

    def test_basic_fields(self):
        assert self.source.source_id == "rhl:a24fa9b9-23b9-0f25-03b8-1d59c50669f2"
        assert self.source.event_type == EventType.DEATH
        assert self.source.event == DatePlace(date=Date(year=1944, month=3, day=24), place="Thorn")

    def test_role_map_includes_partner_as_wife(self):
        """Partner relation should be captured as WIFE (deceased is male)."""
        assert Role.DECEASED in self.source.role_map
        assert Role.FATHER in self.source.role_map
        assert Role.MOTHER in self.source.role_map
        assert Role.WIFE in self.source.role_map  # Partner mapped to WIFE
        assert len(self.source.role_map) == 4

    def test_deceased_facts(self):
        assert NameFact(role=Role.DECEASED, value=Name(first="Adolf", second="Hubert", last="Lamerigts")) in self.source.role_facts
        assert SexFact(role=Role.DECEASED, value=Sex.MALE) in self.source.role_facts
        assert AgeYearsFact(role=Role.DECEASED, value=65) in self.source.role_facts
        assert BirthFact(role=Role.DECEASED, value=DatePlace(date=None, place="Thorn")) in self.source.role_facts

    def test_wife_facts(self):
        """Partner (Maria Lucia Sniekers) should be captured with her facts."""
        assert NameFact(role=Role.WIFE, value=Name(first="Maria", second="Lucia", last="Sniekers")) in self.source.role_facts

    def test_event_remark_captured(self):
        assert self.source.metadata["event_remark"] == "echtgenoot"


class TestDeathWithRelationPP:
    """Test parsing of FMM_death_0.json - death with RelationPP (person-to-person relationship)."""

    def setup_method(self):
        response = load_fixture("FMM_death_0.json")
        self.source = parsing.to_source("bhi", "3de35cee-a189-9ac5-7946-fe572dfec5e4", "http://api", response)

    def test_basic_fields(self):
        assert self.source.source_id == "bhi:3de35cee-a189-9ac5-7946-fe572dfec5e4"
        assert self.source.event_type == EventType.DEATH
        assert self.source.event == DatePlace(date=Date(year=1971, month=1, day=3), place="Vught")

    def test_role_map_includes_spouse_from_relation_pp(self):
        """RelationPP with 'Relatie' type should capture the spouse."""
        assert Role.DECEASED in self.source.role_map
        assert Role.FATHER in self.source.role_map
        assert Role.MOTHER in self.source.role_map
        # Johannes Smulders from RelationPP should be captured
        assert Role.WIFE in self.source.role_map or Role.HUSBAND in self.source.role_map
        assert len(self.source.role_map) == 4

    def test_deceased_facts(self):
        assert NameFact(role=Role.DECEASED, value=Name(first="Petronella", last="Son", prefix="van")) in self.source.role_facts

    def test_spouse_from_relation_pp_has_facts(self):
        """Johannes Smulders from RelationPP should have name captured."""
        spouse_role = Role.WIFE if Role.WIFE in self.source.role_map else Role.HUSBAND
        assert NameFact(role=spouse_role, value=Name(first="Johannes", last="Smulders")) in self.source.role_facts

    def test_scan_metadata(self):
        scans = self.source.metadata.get("scans", [])
        assert len(scans) == 1
        assert scans[0]["uri"] == "https://images.memorix.nl/bhic/thumb/640x480/6e2f8729-ad86-b22c-25fc-dc2059339a8e.jpg"
        assert scans[0]["uri_preview"] == "https://images.memorix.nl/bhic/thumb/250x250/6e2f8729-ad86-b22c-25fc-dc2059339a8e.jpg"
        assert scans[0]["order"] == 1


class TestBirthWithWitnessesAndExtendedFields:
    """Test parsing of MFF_birth_0.json - birth with witnesses, PersonAgeLiteral, Residence, scan metadata."""

    def setup_method(self):
        response = load_fixture("MFF_birth_0.json")
        self.source = parsing.to_source("sha", "e412b62b-a251-02f3-4a43-d1e92dc02d67", "http://api", response)

    def test_basic_fields(self):
        assert self.source.source_id == "sha:e412b62b-a251-02f3-4a43-d1e92dc02d67"
        assert self.source.event_type == EventType.BIRTH
        assert self.source.event == DatePlace(date=Date(year=1898, month=3, day=27), place="Drunen")

    def test_role_map(self):
        assert Role.CHILD in self.source.role_map
        assert Role.FATHER in self.source.role_map
        assert Role.MOTHER in self.source.role_map
        assert len(self.source.role_map) == 3

    def test_child_facts(self):
        assert NameFact(role=Role.CHILD, value=Name(first="Cornelis", second="Leonardus Josephus", last="Pijnenborg")) in self.source.role_facts
        assert SexFact(role=Role.CHILD, value=Sex.MALE) in self.source.role_facts
        assert BirthFact(role=Role.CHILD, value=DatePlace(date=Date(year=1898, month=3, day=27), place="Drunen")) in self.source.role_facts

    def test_father_age_from_person_age_literal(self):
        """Father's age (35) is in PersonAgeLiteral, not PersonAgeYears."""
        assert AgeYearsFact(role=Role.FATHER, value=35) in self.source.role_facts

    def test_father_residence(self):
        """Father's residence should be captured."""
        assert ResidenceFact(role=Role.FATHER, value="Drunen") in self.source.role_facts

    def test_father_profession(self):
        assert ProfessionFact(role=Role.FATHER, value="landbouwer") in self.source.role_facts

    def test_mother_residence(self):
        """Mother's residence should be captured."""
        assert ResidenceFact(role=Role.MOTHER, value="Drunen") in self.source.role_facts

    def test_mother_profession(self):
        assert ProfessionFact(role=Role.MOTHER, value="zonder beroep") in self.source.role_facts

    def test_witnesses(self):
        assert len(self.source.witnesses) == 2

        # First witness: Jan Johannesze van Loon, age 56, landbouwer, Drunen
        witness1 = self.source.witnesses[0]
        assert witness1.name == Name(first="Jan", second="Johannesze", last="Loon", prefix="van")
        assert witness1.age_years == 56
        assert witness1.profession == "landbouwer"
        assert witness1.residence == "Drunen"

        # Second witness: Johannes Veltman, age 59, secretaris, Drunen
        witness2 = self.source.witnesses[1]
        assert witness2.name == Name(first="Johannes", last="Veltman")
        assert witness2.age_years == 59
        assert witness2.profession == "secretaris"
        assert witness2.residence == "Drunen"

    def test_scan_metadata_all_fields(self):
        scans = self.source.metadata.get("scans", [])
        assert len(scans) == 1
        assert scans[0]["uri"] == "https://images.memorix.nl/sha/thumb/640x480/e714ac91-d39e-e864-dd20-59066294dbf6.jpg"
        assert scans[0]["uri_preview"] == "https://images.memorix.nl/sha/thumb/250x250/e714ac91-d39e-e864-dd20-59066294dbf6.jpg"
        assert scans[0]["uri_viewer"] == "https://salha.nl/bronnen/genealogy/personen/deeds/e412b62b-a251-02f3-4a43-d1e92dc02d67"
        assert scans[0]["order"] == 1


class TestMarriageWithWitnesses:
    """Test parsing of marriage_with_witnesses.json - marriage with witnesses, extended fields."""

    def setup_method(self):
        response = load_fixture("marriage_with_witnesses.json")
        self.source = parsing.to_source("abl", "709fbcad-2d48-5bc5-184c-95b6ad7447e0", "http://api", response)

    def test_basic_fields(self):
        assert self.source.source_id == "abl:709fbcad-2d48-5bc5-184c-95b6ad7447e0"
        assert self.source.event_type == EventType.MARRIAGE
        assert self.source.event == DatePlace(date=Date(year=1920, month=10, day=26), place="Dworp")

    def test_role_map_has_all_persons(self):
        """Marriage should have husband, wife, and all 4 parents."""
        assert Role.HUSBAND in self.source.role_map
        assert Role.WIFE in self.source.role_map
        assert Role.HUSBAND_FATHER in self.source.role_map
        assert Role.HUSBAND_MOTHER in self.source.role_map
        assert Role.WIFE_FATHER in self.source.role_map
        assert Role.WIFE_MOTHER in self.source.role_map
        # Note: "other:Vorige partner bruidegom" is not a known relation type
        assert len(self.source.role_map) == 6

    def test_husband_facts(self):
        assert NameFact(role=Role.HUSBAND, value=Name(first="Joannes", second="Franciscus", last="Deneyer")) in self.source.role_facts
        assert SexFact(role=Role.HUSBAND, value=Sex.MALE) in self.source.role_facts
        assert AgeYearsFact(role=Role.HUSBAND, value=29) in self.source.role_facts
        assert ProfessionFact(role=Role.HUSBAND, value="veehandelaar") in self.source.role_facts
        assert ResidenceFact(role=Role.HUSBAND, value="Halle") in self.source.role_facts
        assert BirthFact(role=Role.HUSBAND, value=DatePlace(date=Date(year=1891, month=1, day=31), place="Beersel")) in self.source.role_facts

    def test_wife_facts(self):
        assert NameFact(role=Role.WIFE, value=Name(first="Cecile", second="Marguerite Jacqueline Romaine", last="Smulders")) in self.source.role_facts
        assert SexFact(role=Role.WIFE, value=Sex.FEMALE) in self.source.role_facts
        assert AgeYearsFact(role=Role.WIFE, value=24) in self.source.role_facts
        assert ProfessionFact(role=Role.WIFE, value="zonder beroep") in self.source.role_facts
        assert ResidenceFact(role=Role.WIFE, value="Dworp") in self.source.role_facts
        assert BirthFact(role=Role.WIFE, value=DatePlace(date=Date(year=1896, month=7, day=20), place="Dworp")) in self.source.role_facts

    def test_husband_father_facts(self):
        assert NameFact(role=Role.HUSBAND_FATHER, value=Name(first="Jan", second="Frans", last="Deneyer")) in self.source.role_facts
        assert SexFact(role=Role.HUSBAND_FATHER, value=Sex.MALE) in self.source.role_facts
        assert ResidenceFact(role=Role.HUSBAND_FATHER, value="Halle") in self.source.role_facts

    def test_husband_mother_facts(self):
        assert NameFact(role=Role.HUSBAND_MOTHER, value=Name(first="Joanna", second="Adela", last="Simeons")) in self.source.role_facts
        assert SexFact(role=Role.HUSBAND_MOTHER, value=Sex.FEMALE) in self.source.role_facts
        assert ProfessionFact(role=Role.HUSBAND_MOTHER, value="zonder beroep") in self.source.role_facts
        assert ResidenceFact(role=Role.HUSBAND_MOTHER, value="Halle") in self.source.role_facts

    def test_wife_father_facts(self):
        assert NameFact(role=Role.WIFE_FATHER, value=Name(first="Jaak", last="Smulders")) in self.source.role_facts
        assert SexFact(role=Role.WIFE_FATHER, value=Sex.MALE) in self.source.role_facts
        assert AgeYearsFact(role=Role.WIFE_FATHER, value=61) in self.source.role_facts
        assert ProfessionFact(role=Role.WIFE_FATHER, value="smid") in self.source.role_facts
        assert ResidenceFact(role=Role.WIFE_FATHER, value="Dworp") in self.source.role_facts

    def test_wife_mother_facts(self):
        assert NameFact(role=Role.WIFE_MOTHER, value=Name(first="Maria", last="Algoet")) in self.source.role_facts
        assert SexFact(role=Role.WIFE_MOTHER, value=Sex.FEMALE) in self.source.role_facts
        assert AgeYearsFact(role=Role.WIFE_MOTHER, value=51) in self.source.role_facts
        assert ProfessionFact(role=Role.WIFE_MOTHER, value="huishoudster") in self.source.role_facts
        assert ResidenceFact(role=Role.WIFE_MOTHER, value="Dworp") in self.source.role_facts

    def test_witnesses(self):
        assert len(self.source.witnesses) == 2

        # First witness: Jan Baptist Deneyer, age 48, bierhandelaar, Beersel
        witness1 = self.source.witnesses[0]
        assert witness1.name == Name(first="Jan", second="Baptist", last="Deneyer")
        assert witness1.age_years == 48
        assert witness1.profession == "bierhandelaar"
        assert witness1.residence == "Beersel"

        # Second witness: Karel Smulders, age 27, smid, Etterbeek
        witness2 = self.source.witnesses[1]
        assert witness2.name == Name(first="Karel", last="Smulders")
        assert witness2.age_years == 27
        assert witness2.profession == "smid"
        assert witness2.residence == "Etterbeek"

    def test_metadata(self):
        assert self.source.metadata["institution"] == "Rijksarchief België (Leuven)"
        assert self.source.metadata["collection"] == "Burgerlijke stand Provincie Vlaams Brabant"
        assert self.source.metadata["document_number"] == "84"
        assert self.source.metadata["source_type"] == "BS Huwelijk"
        # SourceRemark is a list
        assert "source_remarks" in self.source.metadata
        assert len(self.source.metadata["source_remarks"]) == 3
