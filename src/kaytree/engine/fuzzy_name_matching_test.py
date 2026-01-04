import pytest

from kaytree.engine.fuzzy_name_matching import samish_name
from kaytree.graph.models import Name


@pytest.mark.parametrize(
  "name1,name2,last_only,expected",
  [
    # Same family - same surname, different first name
    (
      Name(first="Antoon", last="Lamerigts", second="Hubert"),
      Name(first="Adolf", last="Lamerigts", second="Hubert"),
      True,
      True,
    ),
    (
      Name(first="Antoon", last="Lamerigts"),
      Name(first="Adolf", last="Lamerigts"),
      False,
      False,
    ),
    # Married couple - different surnames
    (
      Name(first="Adolf", last="Lamerigts", second="Hubert"),
      Name(first="Maria", last="Sniekers", second="Lucia"),
      True,
      False,
    ),
    # Surname spelling variation: Lamerigts vs Lamerichs
    (
      Name(first="Adolf", last="Lamerigts"),
      Name(first="Adolf", last="Lamerichs"),
      True,
      True,
    ),
    # ij/y variation: Steijvers vs Steyvers
    (
      Name(first="Ludovica", last="Steijvers"),
      Name(first="Ludovica", last="Steyvers"),
      True,
      True,
    ),
    # Same person exact match
    (
      Name(first="Adolf", last="Lamerigts", second="Hubert"),
      Name(first="Adolf", last="Lamerigts", second="Hubert"),
      False,
      True,
    ),
    # First name transcription variation: Gertrudis vs Gertrudus
    (
      Name(first="Gertrudis", last="Sentjens", second="Hubertina"),
      Name(first="Gertrudus", last="Sentjens", second="Hubertina"),
      False,
      True,
    ),
    # Surname typo: Sniekers vs Sniekrs
    (
      Name(first="Theodoor", last="Sniekers"),
      Name(first="Theodoor", last="Sniekrs"),
      False,
      True,
    ),
    # Completely different people
    (
      Name(first="Cornelis", last="Pulles"),
      Name(first="Maria", last="Smulders"),
      False,
      False,
    ),
    # Latin first name: Cornelis vs Cornelius
    (
      Name(first="Cornelis", last="Pulles"),
      Name(first="Cornelius", last="Pulles"),
      False,
      True,
    ),
    # Latin/Dutch name variant: Jakob vs Jacobus (distance 3, same first letter)
    (
      Name(first="Jakob", last="Sentjens"),
      Name(first="Jacobus", last="Sentjens"),
      False,
      True,
    ),
    # Different first names with distance 3: Lambert vs Hubert (different first letter)
    (
      Name(first="Lambert", last="Lamerigts"),
      Name(first="Hubert", last="Lamerigts"),
      False,
      False,
    ),
    # Short name should not match longer name: Jan vs Jakob (distance 3, but Jan is too short)
    (
      Name(first="Jan", last="Sentjens"),
      Name(first="Jakob", last="Sentjens"),
      False,
      False,
    ),
    # Second name matching - same second name
    (
      Name(first="Adolf", last="Lamerigts", second="Hubert"),
      Name(first="Adolf", last="Lamerigts", second="Hubert"),
      False,
      True,
    ),
    # Second name matching - similar second name
    (
      Name(first="Adolf", last="Lamerigts", second="Hubert"),
      Name(first="Adolf", last="Lamerigts", second="Hubertus"),
      False,
      True,
    ),
    # Second name matching - different second name (same count)
    (
      Name(first="Adolf", last="Lamerigts", second="Hubert"),
      Name(first="Adolf", last="Lamerigts", second="Johannes"),
      False,
      False,
    ),
    # Second name matching - different count, ignored
    (
      Name(first="Adolf", last="Lamerigts", second="Hubert Antonius"),
      Name(first="Adolf", last="Lamerigts", second="Hubert"),
      False,
      True,
    ),
    # Second name matching - one missing, ignored
    (
      Name(first="Adolf", last="Lamerigts", second="Hubert"),
      Name(first="Adolf", last="Lamerigts"),
      False,
      True,
    ),
    # Second name matching - multiple second names match
    (
      Name(first="Andreas", last="Lamerigts", second="Hubertus Antonius"),
      Name(first="Andreas", last="Lamerigts", second="Hubertus Antonius"),
      False,
      True,
    ),
    # Second name matching - multiple second names, one differs
    (
      Name(first="Andreas", last="Lamerigts", second="Hubertus Antonius"),
      Name(first="Andreas", last="Lamerigts", second="Hubertus Johannes"),
      False,
      False,
    ),
    # Subsequence matching - person goes by middle name: Frans Lambert vs Lambert
    (
      Name(first="Frans", last="Lamerichs", second="Lambert"),
      Name(first="Lambert", last="Lamerigts"),
      False,
      True,
    ),
    # Subsequence matching - order matters: Lambert Frans vs Frans Lambert (wrong order)
    (
      Name(first="Lambert", last="Lamerigts", second="Frans"),
      Name(first="Frans", last="Lamerigts", second="Lambert"),
      False,
      False,
    ),
    # Subsequence matching - AC matches ABC
    (
      Name(first="Adolf", last="Lamerigts", second="Cornelis"),
      Name(first="Adolf", last="Lamerigts", second="Bernardus Cornelis"),
      False,
      True,
    ),
    # Subsequence matching - BC matches ABC
    (
      Name(first="Bernardus", last="Lamerigts", second="Cornelis"),
      Name(first="Adolf", last="Lamerigts", second="Bernardus Cornelis"),
      False,
      True,
    ),
    # Subsequence matching - BA does NOT match ABC (wrong order)
    (
      Name(first="Bernardus", last="Lamerigts", second="Adolf"),
      Name(first="Adolf", last="Lamerigts", second="Bernardus Cornelis"),
      False,
      False,
    ),
  ],
)
def test_samish_name(name1: Name, name2: Name, last_only: bool, expected: bool):
  assert samish_name(name1, name2, last_only=last_only) == expected
