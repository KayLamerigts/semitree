"""Tests for GEDCOM export."""

from gedcom.element.individual import IndividualElement
from gedcom.parser import Parser

from kaytree.graph import querying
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
from kaytree.visualization.gedcom import (
  _format_date,
  _format_name_gedcom,
  export_gedcom,
)


class TestFormatDate:
  def test_full_date(self) -> None:
    date = Date(year=1962, month=3, day=2)
    assert _format_date(date) == "2 MAR 1962"

  def test_month_and_year(self) -> None:
    date = Date(year=1962, month=3)
    assert _format_date(date) == "MAR 1962"

  def test_year_only(self) -> None:
    date = Date(year=1962)
    assert _format_date(date) == "1962"


class TestFormatNameGedcom:
  def test_simple_name(self) -> None:
    name = Name(first="Jan", last="Lamerigts")
    assert _format_name_gedcom(name) == "Jan /Lamerigts/"

  def test_name_with_second(self) -> None:
    name = Name(first="Anna", second="Maria", last="Kerkhof")
    assert _format_name_gedcom(name) == "Anna Maria /Kerkhof/"

  def test_name_with_prefix(self) -> None:
    name = Name(first="Gertrudis", prefix="van den", last="Berg")
    assert _format_name_gedcom(name) == "Gertrudis /van den Berg/"

  def test_name_with_second_and_prefix(self) -> None:
    name = Name(first="Anna", second="Maria", prefix="van de", last="Kerkhof")
    assert _format_name_gedcom(name) == "Anna Maria /van de Kerkhof/"


class TestExportGedcom:
  def test_generated_gedcom_is_valid_strict_mode(self, test_sources_main: list[Source], tmp_path) -> None:
    """Validate exported GEDCOM parses correctly with strict mode."""
    graph = querying.create_graph(test_sources_main)
    output_path = tmp_path / "test.ged"
    export_gedcom(graph, output_path)

    # Parse with strict mode - will raise on invalid GEDCOM
    parser = Parser()
    parser.parse_file(str(output_path), strict=True)

    # Verify individuals exist
    elements = parser.get_element_dictionary()
    individuals = [e for e in elements.values() if isinstance(e, IndividualElement)]

    # Should have 11 persons from the fixture
    assert len(individuals) == 11

  def test_gedcom_contains_expected_names(self, test_sources_main: list[Source], tmp_path) -> None:
    """Verify names are correctly formatted in output."""
    graph = querying.create_graph(test_sources_main)
    output_path = tmp_path / "test.ged"
    export_gedcom(graph, output_path)

    content = output_path.read_text()

    # Check for expected names with GEDCOM format
    assert "Jan /Lamerigts/" in content
    assert "Gertrudis /van den Berg/" in content  # Dutch prefix
    assert "Anna Maria /van de Kerkhof/" in content  # Second name + prefix

  def test_gedcom_contains_dates(self, test_sources_main: list[Source], tmp_path) -> None:
    """Verify dates are correctly formatted."""
    graph = querying.create_graph(test_sources_main)
    output_path = tmp_path / "test.ged"
    export_gedcom(graph, output_path)

    content = output_path.read_text()

    # Check for expected dates in GEDCOM format
    assert "2 MAR 1962" in content  # P1 birth
    assert "12 JUN 1990" in content  # P1 marriage
    assert "5 JAN 2010" in content  # P2 death

  def test_gedcom_contains_places(self, test_sources_main: list[Source], tmp_path) -> None:
    """Verify places are included."""
    graph = querying.create_graph(test_sources_main)
    output_path = tmp_path / "test.ged"
    export_gedcom(graph, output_path)

    content = output_path.read_text()

    assert "Tilburg" in content
    assert "Eindhoven" in content
    assert "Thorn" in content

  def test_gedcom_contains_source_urls(self, test_sources_main: list[Source], tmp_path) -> None:
    """Verify source URLs are included."""
    graph = querying.create_graph(test_sources_main)
    output_path = tmp_path / "test.ged"
    export_gedcom(graph, output_path)

    content = output_path.read_text()

    # Check for URL custom tag
    assert "_URL https://example.com/s0" in content

  def test_gedcom_contains_families(self, test_sources_main: list[Source], tmp_path) -> None:
    """Verify family records are created."""
    graph = querying.create_graph(test_sources_main)
    output_path = tmp_path / "test.ged"
    export_gedcom(graph, output_path)

    content = output_path.read_text()

    # Should have FAM records
    assert "0 @F" in content
    assert "1 HUSB @I" in content
    assert "1 WIFE @I" in content
    assert "1 CHIL @I" in content

  def test_gedcom_header_and_trailer(self, test_sources_main: list[Source], tmp_path) -> None:
    """Verify header and trailer are present."""
    graph = querying.create_graph(test_sources_main)
    output_path = tmp_path / "test.ged"
    export_gedcom(graph, output_path)

    content = output_path.read_text()

    assert content.startswith("0 HEAD")
    assert "1 SOUR Kaytree" in content
    assert "2 VERS 5.5.1" in content
    assert "1 CHAR UTF-8" in content
    assert content.strip().endswith("0 TRLR")

  def test_gedcom_sex_from_roles(self, test_sources_main: list[Source], tmp_path) -> None:
    """Verify sex is inferred from roles."""
    graph = querying.create_graph(test_sources_main)
    output_path = tmp_path / "test.ged"
    export_gedcom(graph, output_path)

    content = output_path.read_text()

    # Should have sex indicators
    assert "1 SEX M" in content
    assert "1 SEX F" in content

  def test_single_person_export(self, tmp_path) -> None:
    """Test export with minimal single person."""
    sources = [
      Source(
        source_id="test1",
        event_type=EventType.BIRTH,
        urls={"openarchieven": "https://example.com/test"},
        metadata={},
        event=DatePlace(date=Date(1900, 1, 1), place="Amsterdam"),
        role_map={Role.CHILD: "P1"},
        role_facts=[NameFact(role=Role.CHILD, value=Name(first="Test", last="Person"))],
      )
    ]
    graph = querying.create_graph(sources)
    output_path = tmp_path / "single.ged"
    export_gedcom(graph, output_path)

    # Should parse without errors
    parser = Parser()
    parser.parse_file(str(output_path), strict=True)

    elements = parser.get_element_dictionary()
    individuals = [e for e in elements.values() if isinstance(e, IndividualElement)]
    assert len(individuals) == 1

  def test_previous_spouse_in_notes(self, tmp_path) -> None:
    """Test that previous spouse info is included in notes."""
    sources = [
      Source(
        source_id="death1",
        event_type=EventType.DEATH,
        urls={},
        metadata={},
        event=DatePlace(date=Date(1920, 5, 10)),
        role_map={Role.DECEASED: "P1"},
        role_facts=[NameFact(role=Role.DECEASED, value=Name(first="Maria", last="Janssen"))],
        origin=SourceOrigin.API,
        previous_spouse=Name(first="Pieter", last="Berg"),
      )
    ]
    graph = querying.create_graph(sources)
    output_path = tmp_path / "prev_spouse.ged"
    export_gedcom(graph, output_path)

    content = output_path.read_text()
    assert "Previously married to Pieter Berg (deceased)" in content

    # Should still parse
    parser = Parser()
    parser.parse_file(str(output_path), strict=True)
