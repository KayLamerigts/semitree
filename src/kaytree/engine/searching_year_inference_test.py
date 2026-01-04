from kaytree.engine.searching import PersonSearchContext, SearchContext
from kaytree.engine.searching_year_inference import (
  MAX_LIFESPAN,
  MAX_MARRIAGE_AGE,
  MAX_PARENT_AGE,
  MIN_MARRIAGE_AGE,
  MIN_PARENT_AGE,
  YEAR_MARGIN,
  infer_birth_year_bounds,
  infer_birth_years,
  infer_death_year_bounds,
  infer_marriage_year_bounds,
  infer_year_range,
)
from kaytree.graph.models import Date, EventType, Role


def birth_dates(*years: int) -> list[Date]:
  """Helper to create birth_dates from years."""
  return [Date(year=y) for y in years]


def death_dates(*years: int) -> list[Date]:
  """Helper to create death_dates from years."""
  return [Date(year=y) for y in years]


def marriage_dates(*years: int) -> list[Date]:
  """Helper to create marriage_dates from years."""
  return [Date(year=y) for y in years]


class TestInferBirthYears:
  """Tests for infer_birth_years helper function."""

  def test_empty_context(self):
    person = PersonSearchContext()
    assert infer_birth_years(person) == []

  def test_direct_birth_years(self):
    person = PersonSearchContext(birth_dates=birth_dates(1900, 1901))
    assert infer_birth_years(person) == [1900, 1901]

  def test_from_datestamped_age(self):
    # Age 45 at event in 1945 -> born 1900
    person = PersonSearchContext(datestamped_ages=[(45, Date(year=1945))])
    assert infer_birth_years(person) == [1900]

  def test_multiple_datestamped_ages(self):
    # Age 45 at 1945 -> 1900, age 50 at 1950 -> 1900
    person = PersonSearchContext(
      datestamped_ages=[
        (45, Date(year=1945)),
        (50, Date(year=1950)),
      ]
    )
    assert infer_birth_years(person) == [1900]

  def test_combined_sources(self):
    # Direct: 1900, from age: 1901 (age 44 at 1945)
    person = PersonSearchContext(
      birth_dates=birth_dates(1900),
      datestamped_ages=[(44, Date(year=1945))],
    )
    assert infer_birth_years(person) == [1900, 1901]

  def test_datestamped_age_with_full_date(self):
    # Age 30 at March 15, 1930 -> born 1900
    person = PersonSearchContext(datestamped_ages=[(30, Date(year=1930, month=3, day=15))])
    assert infer_birth_years(person) == [1900]


class TestInferBirthYearBounds:
  """Tests for birth year bounds inference."""

  def test_empty_context(self):
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(),
    )
    assert infer_birth_year_bounds(ctx) == (None, None)

  def test_from_target_birth_year(self):
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(birth_dates=birth_dates(1900)),
    )
    assert infer_birth_year_bounds(ctx) == (1900 - YEAR_MARGIN, 1900 + YEAR_MARGIN)

  def test_from_target_datestamped_age(self):
    # Age 50 at 1950 -> born 1900
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(datestamped_ages=[(50, Date(year=1950))]),
    )
    assert infer_birth_year_bounds(ctx) == (1900 - YEAR_MARGIN, 1900 + YEAR_MARGIN)

  def test_from_father_birth(self):
    # Father born 1870 -> target born 1870+15 to 1870+50
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(),
      father=PersonSearchContext(birth_dates=birth_dates(1870)),
    )
    assert infer_birth_year_bounds(ctx) == (1870 + MIN_PARENT_AGE, 1870 + MAX_PARENT_AGE)

  def test_from_father_datestamped_age(self):
    # Father age 40 at 1910 -> father born 1870 -> target born 1885-1920
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(),
      father=PersonSearchContext(datestamped_ages=[(40, Date(year=1910))]),
    )
    assert infer_birth_year_bounds(ctx) == (1870 + MIN_PARENT_AGE, 1870 + MAX_PARENT_AGE)

  def test_from_mother_birth(self):
    # Mother born 1875 -> target born 1875+15 to 1875+50
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(),
      mother=PersonSearchContext(birth_dates=birth_dates(1875)),
    )
    assert infer_birth_year_bounds(ctx) == (1875 + MIN_PARENT_AGE, 1875 + MAX_PARENT_AGE)

  def test_from_father_death(self):
    # Father died 1910 -> target born before 1910 + margin
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(),
      father=PersonSearchContext(death_dates=death_dates(1910)),
    )
    assert infer_birth_year_bounds(ctx) == (None, 1910 + YEAR_MARGIN)

  def test_from_mother_death(self):
    # Mother died 1915 -> target born before 1915 + margin
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(),
      mother=PersonSearchContext(death_dates=death_dates(1915)),
    )
    assert infer_birth_year_bounds(ctx) == (None, 1915 + YEAR_MARGIN)

  def test_from_child_birth(self):
    # Child born 1930 -> target was 15-50 at child's birth -> target born 1880-1915
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(),
      child=PersonSearchContext(birth_dates=birth_dates(1930)),
    )
    assert infer_birth_year_bounds(ctx) == (1930 - MAX_PARENT_AGE, 1930 - MIN_PARENT_AGE)

  def test_combined_constraints_tightest_wins(self):
    # Target born 1900, father born 1870 (-> 1885-1920), mother born 1875 (-> 1890-1925)
    # Tightest: max(1899, 1885, 1890) = 1899, min(1901, 1920, 1925) = 1901
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(birth_dates=birth_dates(1900)),
      father=PersonSearchContext(birth_dates=birth_dates(1870)),
      mother=PersonSearchContext(birth_dates=birth_dates(1875)),
    )
    start, end = infer_birth_year_bounds(ctx)
    assert start == 1900 - YEAR_MARGIN  # From target (tightest lower)
    assert end == 1900 + YEAR_MARGIN  # From target (tightest upper)

  def test_from_child_death_only(self):
    """Child died 1878, no birth known -> constrains parent birth."""
    # This is the Christiaan Russens case:
    # - Francijna Russens died 1878, no birth date known
    # - Her father Christiaan must have been born before 1878 - 15 = 1863
    # - Lower bound: 1878 - 100 - 50 = 1728 (child could live 100 years, parent at most 50 older)
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(),
      child=PersonSearchContext(death_dates=death_dates(1878)),
    )
    start, end = infer_birth_year_bounds(ctx)
    assert start == 1878 - MAX_LIFESPAN - MAX_PARENT_AGE  # 1728
    assert end == 1878 - MIN_PARENT_AGE  # 1863

  def test_child_death_rejects_1917_birth_for_1878_death(self):
    """Verify that a 1917 birth record is rejected when child died in 1878."""
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(),
      child=PersonSearchContext(death_dates=death_dates(1878)),
    )
    start, end = infer_birth_year_bounds(ctx)
    # A birth in 1917 should be OUTSIDE the valid range
    assert end < 1917  # 1917 > 1863

  def test_child_death_combined_with_birth(self):
    """Child born 1850, died 1878 -> birth constraint is tighter, used."""
    # From birth: 1850 - 50 = 1800 to 1850 - 15 = 1835
    # From death: 1728 to 1863
    # Tightest: max(1800, 1728) = 1800, min(1835, 1863) = 1835
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(),
      child=PersonSearchContext(
        birth_dates=birth_dates(1850),
        death_dates=death_dates(1878),
      ),
    )
    start, end = infer_birth_year_bounds(ctx)
    assert start == 1850 - MAX_PARENT_AGE  # From birth (tighter)
    assert end == 1850 - MIN_PARENT_AGE  # From birth (tighter)

  # === NEW INFERENCES ===

  def test_from_target_marriage(self):
    """Target married 1925 -> born 1865-1910 (married at 15-60)."""
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(marriage_dates=marriage_dates(1925)),
    )
    start, end = infer_birth_year_bounds(ctx)
    assert start == 1925 - MAX_MARRIAGE_AGE  # 1865
    assert end == 1925 - MIN_MARRIAGE_AGE  # 1910

  def test_from_spouse_birth(self):
    """Spouse born 1905 -> constrains target's birth via marriage timing.

    Spouse married at 15-60 -> marriage 1920-1965
    Target married at 15-60 -> target born (1920-60) to (1965-15) = 1860-1950
    """
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(),
      spouse=PersonSearchContext(birth_dates=birth_dates(1905)),
    )
    start, end = infer_birth_year_bounds(ctx)
    # spouse_birth + MIN_MARRIAGE_AGE - MAX_MARRIAGE_AGE = 1905 + 15 - 60 = 1860
    # spouse_birth + MAX_MARRIAGE_AGE - MIN_MARRIAGE_AGE = 1905 + 60 - 15 = 1950
    assert start == 1905 + MIN_MARRIAGE_AGE - MAX_MARRIAGE_AGE  # 1860
    assert end == 1905 + MAX_MARRIAGE_AGE - MIN_MARRIAGE_AGE  # 1950

  def test_from_spouse_death(self):
    """Spouse died 1960 -> target married before spouse died.

    Target married at MIN_MARRIAGE_AGE, so target born <= 1960 - 15 = 1945.
    """
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(),
      spouse=PersonSearchContext(death_dates=death_dates(1960)),
    )
    start, end = infer_birth_year_bounds(ctx)
    assert start is None
    assert end == 1960 - MIN_MARRIAGE_AGE  # 1945

  def test_from_spouse_marriage(self):
    """Spouse married 1930 -> target also married 1930.

    Target married at 15-60 -> target born 1870-1915.
    """
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(),
      spouse=PersonSearchContext(marriage_dates=marriage_dates(1930)),
    )
    start, end = infer_birth_year_bounds(ctx)
    assert start == 1930 - MAX_MARRIAGE_AGE  # 1870
    assert end == 1930 - MIN_MARRIAGE_AGE  # 1915


class TestInferDeathYearBounds:
  """Tests for death year bounds inference."""

  def test_empty_context(self):
    ctx = SearchContext(
      target_event=EventType.DEATH,
      target_role=Role.DECEASED,
      target=PersonSearchContext(),
    )
    assert infer_death_year_bounds(ctx) == (None, None)

  def test_from_target_death_year(self):
    ctx = SearchContext(
      target_event=EventType.DEATH,
      target_role=Role.DECEASED,
      target=PersonSearchContext(death_dates=death_dates(1950)),
    )
    assert infer_death_year_bounds(ctx) == (1950 - YEAR_MARGIN, 1950 + YEAR_MARGIN)

  def test_from_target_birth_year(self):
    # Born 1900 -> dies 1915 to 2000 (MIN_PARENT_AGE to MAX_LIFESPAN)
    # We use MIN_PARENT_AGE because we're searching for ancestors who had children
    ctx = SearchContext(
      target_event=EventType.DEATH,
      target_role=Role.DECEASED,
      target=PersonSearchContext(birth_dates=birth_dates(1900)),
    )
    assert infer_death_year_bounds(ctx) == (1900 + MIN_PARENT_AGE, 1900 + MAX_LIFESPAN)

  def test_from_target_datestamped_age(self):
    # Age 50 at 1950 -> born 1900 -> dies 1915-2000
    ctx = SearchContext(
      target_event=EventType.DEATH,
      target_role=Role.DECEASED,
      target=PersonSearchContext(datestamped_ages=[(50, Date(year=1950))]),
    )
    assert infer_death_year_bounds(ctx) == (1900 + MIN_PARENT_AGE, 1900 + MAX_LIFESPAN)

  def test_from_child_birth(self):
    # Child born 1930 -> target alive at 1930, dies within 85 years
    ctx = SearchContext(
      target_event=EventType.DEATH,
      target_role=Role.DECEASED,
      target=PersonSearchContext(),
      child=PersonSearchContext(birth_dates=birth_dates(1930)),
    )
    assert infer_death_year_bounds(ctx) == (
      1930 - YEAR_MARGIN,
      1930 + MAX_LIFESPAN - MIN_PARENT_AGE,
    )

  def test_combined_birth_and_child(self):
    # Born 1900, child born 1930
    # From birth: 1915-2000 (birth + MIN_PARENT_AGE to birth + MAX_LIFESPAN)
    # From child: 1929-2015
    # Combined: max(1915, 1929) = 1929, min(2000, 2015) = 2000
    ctx = SearchContext(
      target_event=EventType.DEATH,
      target_role=Role.DECEASED,
      target=PersonSearchContext(birth_dates=birth_dates(1900)),
      child=PersonSearchContext(birth_dates=birth_dates(1930)),
    )
    start, end = infer_death_year_bounds(ctx)
    assert start == 1930 - YEAR_MARGIN  # From child (tightest lower)
    assert end == 1900 + MAX_LIFESPAN  # From birth (tightest upper)

  def test_from_spouse_birth(self):
    # Spouse born 1905 -> married at least at 1920, target alive then
    # Lower: spouse_birth + MIN_MARRIAGE_AGE = 1905 + 15 = 1920
    # Upper: None (no constraint)
    ctx = SearchContext(
      target_event=EventType.DEATH,
      target_role=Role.DECEASED,
      target=PersonSearchContext(),
      spouse=PersonSearchContext(birth_dates=birth_dates(1905)),
    )
    assert infer_death_year_bounds(ctx) == (1905 + MIN_MARRIAGE_AGE, None)

  def test_from_child_death_only(self):
    """Child died 1878, no birth known -> constrains parent death."""
    # Parent was alive at child's birth
    # Child could have just been born (so parent died at earliest 1878 - YEAR_MARGIN)
    # Child could have lived MAX_LIFESPAN years, parent could have been MIN_PARENT_AGE at birth
    # Upper bound: child_death + MAX_LIFESPAN - MIN_PARENT_AGE
    ctx = SearchContext(
      target_event=EventType.DEATH,
      target_role=Role.DECEASED,
      target=PersonSearchContext(),
      child=PersonSearchContext(death_dates=death_dates(1878)),
    )
    start, end = infer_death_year_bounds(ctx)
    assert start == 1878 - YEAR_MARGIN  # Parent alive at child's birth
    assert end == 1878 + MAX_LIFESPAN - MIN_PARENT_AGE  # 1963

  def test_child_death_combined_with_birth(self):
    """Child born 1850, died 1878 -> birth constraint is tighter for lower."""
    # From birth: 1849 to 1935 (child_birth - YEAR_MARGIN to child_birth + MAX_LIFESPAN - MIN_PARENT_AGE)
    # From death: 1877 to 1963
    # Tightest: max(1849, 1877) = 1877, min(1935, 1963) = 1935
    ctx = SearchContext(
      target_event=EventType.DEATH,
      target_role=Role.DECEASED,
      target=PersonSearchContext(),
      child=PersonSearchContext(
        birth_dates=birth_dates(1850),
        death_dates=death_dates(1878),
      ),
    )
    start, end = infer_death_year_bounds(ctx)
    assert start == 1878 - YEAR_MARGIN  # From death (tighter lower)
    assert end == 1850 + MAX_LIFESPAN - MIN_PARENT_AGE  # From birth (tighter upper)

  # === NEW INFERENCES ===

  def test_from_target_marriage(self):
    """Target married 1925 -> alive at marriage, dies within remaining lifespan.

    Married at MIN_MARRIAGE_AGE (15) to MAX_MARRIAGE_AGE (60)
    Death: marriage to marriage + (MAX_LIFESPAN - MIN_MARRIAGE_AGE) = 1925 to 2010
    """
    ctx = SearchContext(
      target_event=EventType.DEATH,
      target_role=Role.DECEASED,
      target=PersonSearchContext(marriage_dates=marriage_dates(1925)),
    )
    start, end = infer_death_year_bounds(ctx)
    assert start == 1925  # Alive at marriage
    assert end == 1925 + MAX_LIFESPAN - MIN_MARRIAGE_AGE  # 2010

  def test_from_father_birth(self):
    """Father born 1870 -> target born 1885-1920, dies 1900-2020.

    Target born: father_birth + MIN_PARENT_AGE to MAX_PARENT_AGE = 1885-1920
    Target dies: birth + MIN_PARENT_AGE to birth + MAX_LIFESPAN
    Lower: 1870 + 15 + 15 = 1900
    Upper: 1870 + 50 + 100 = 2020
    """
    ctx = SearchContext(
      target_event=EventType.DEATH,
      target_role=Role.DECEASED,
      target=PersonSearchContext(),
      father=PersonSearchContext(birth_dates=birth_dates(1870)),
    )
    start, end = infer_death_year_bounds(ctx)
    assert start == 1870 + MIN_PARENT_AGE + MIN_PARENT_AGE  # 1900
    assert end == 1870 + MAX_PARENT_AGE + MAX_LIFESPAN  # 2020

  def test_from_father_death(self):
    """Father died 1920 -> target born <= 1921, dies <= 2021.

    Target born <= father_death + margin = 1921
    Target dies <= birth + MAX_LIFESPAN = 1921 + 100 = 2021
    """
    ctx = SearchContext(
      target_event=EventType.DEATH,
      target_role=Role.DECEASED,
      target=PersonSearchContext(),
      father=PersonSearchContext(death_dates=death_dates(1920)),
    )
    start, end = infer_death_year_bounds(ctx)
    assert start is None
    assert end == 1920 + YEAR_MARGIN + MAX_LIFESPAN  # 2021

  def test_from_mother_birth(self):
    """Mother born 1875 -> target born 1890-1925, dies 1905-2025."""
    ctx = SearchContext(
      target_event=EventType.DEATH,
      target_role=Role.DECEASED,
      target=PersonSearchContext(),
      mother=PersonSearchContext(birth_dates=birth_dates(1875)),
    )
    start, end = infer_death_year_bounds(ctx)
    assert start == 1875 + MIN_PARENT_AGE + MIN_PARENT_AGE  # 1905
    assert end == 1875 + MAX_PARENT_AGE + MAX_LIFESPAN  # 2025

  def test_from_mother_death(self):
    """Mother died 1925 -> target born <= 1926, dies <= 2026."""
    ctx = SearchContext(
      target_event=EventType.DEATH,
      target_role=Role.DECEASED,
      target=PersonSearchContext(),
      mother=PersonSearchContext(death_dates=death_dates(1925)),
    )
    start, end = infer_death_year_bounds(ctx)
    assert start is None
    assert end == 1925 + YEAR_MARGIN + MAX_LIFESPAN  # 2026


class TestInferMarriageYearBounds:
  """Tests for marriage year bounds inference."""

  def test_empty_context(self):
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(),
    )
    assert infer_marriage_year_bounds(ctx) == (None, None)

  def test_from_target_birth(self):
    # Born 1900 -> married 1915-1960
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(birth_dates=birth_dates(1900)),
    )
    assert infer_marriage_year_bounds(ctx) == (1900 + MIN_MARRIAGE_AGE, 1900 + MAX_MARRIAGE_AGE)

  def test_from_spouse_birth(self):
    # Spouse born 1905 -> married 1920-1965
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(),
      spouse=PersonSearchContext(birth_dates=birth_dates(1905)),
    )
    assert infer_marriage_year_bounds(ctx) == (1905 + MIN_MARRIAGE_AGE, 1905 + MAX_MARRIAGE_AGE)

  def test_from_child_birth(self):
    # Child born 1930 -> married 1895-1931
    # Lower: parent at most 50 when child born, married at least at 15 -> 1930 - 50 + 15 = 1895
    # Upper: married before child born (+ margin) -> 1931
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(),
      child=PersonSearchContext(birth_dates=birth_dates(1930)),
    )
    assert infer_marriage_year_bounds(ctx) == (1930 - MAX_PARENT_AGE + MIN_MARRIAGE_AGE, 1930 + YEAR_MARGIN)

  def test_from_target_death(self):
    # Target died 1950 -> married before 1950
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(death_dates=death_dates(1950)),
    )
    assert infer_marriage_year_bounds(ctx) == (None, 1950)

  def test_from_spouse_death(self):
    # Spouse died 1960 -> married before 1960
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(),
      spouse=PersonSearchContext(death_dates=death_dates(1960)),
    )
    assert infer_marriage_year_bounds(ctx) == (None, 1960)

  def test_combined_target_and_spouse_birth(self):
    # Target born 1900 (-> 1915-1960), spouse born 1905 (-> 1920-1965)
    # Combined: max(1915, 1920) = 1920, min(1960, 1965) = 1960
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(birth_dates=birth_dates(1900)),
      spouse=PersonSearchContext(birth_dates=birth_dates(1905)),
    )
    assert infer_marriage_year_bounds(ctx) == (1920, 1960)

  def test_combined_all_constraints(self):
    # Target born 1900 (-> 1915-1960)
    # Spouse born 1905 (-> 1920-1965)
    # Child born 1930 (-> <= 1931)
    # Target died 1970 (-> <= 1970)
    # Combined: max(1915, 1920) = 1920, min(1960, 1965, 1931, 1970) = 1931
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(birth_dates=birth_dates(1900), death_dates=death_dates(1970)),
      spouse=PersonSearchContext(birth_dates=birth_dates(1905)),
      child=PersonSearchContext(birth_dates=birth_dates(1930)),
    )
    assert infer_marriage_year_bounds(ctx) == (1920, 1930 + YEAR_MARGIN)

  def test_from_child_death_only(self):
    """Child died 1878, no birth known -> constrains parent marriage."""
    # Marriage happened before child was born
    # Child died at 1878, so child born at latest 1878
    # Upper bound: 1878 + YEAR_MARGIN = 1879
    # Lower bound: child could live MAX_LIFESPAN, born at death - MAX_LIFESPAN = 1778
    # Parent at most MAX_PARENT_AGE at child birth -> born at 1728
    # Married at least at MIN_MARRIAGE_AGE -> 1728 + 15 = 1743 but formula is:
    # (death - MAX_LIFESPAN) - MAX_PARENT_AGE + MIN_MARRIAGE_AGE = 1878 - 100 - 50 + 15 = 1743
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(),
      child=PersonSearchContext(death_dates=death_dates(1878)),
    )
    start, end = infer_marriage_year_bounds(ctx)
    assert start == 1878 - MAX_LIFESPAN - MAX_PARENT_AGE + MIN_MARRIAGE_AGE  # 1743
    assert end == 1878 + YEAR_MARGIN  # 1879

  def test_child_death_combined_with_birth(self):
    """Child born 1850, died 1878 -> birth constraint is tighter."""
    # From birth: lower = 1850 - 50 + 15 = 1815, upper = 1851
    # From death: lower = 1743, upper = 1879
    # Tightest: max(1815, 1743) = 1815, min(1851, 1879) = 1851
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(),
      child=PersonSearchContext(
        birth_dates=birth_dates(1850),
        death_dates=death_dates(1878),
      ),
    )
    start, end = infer_marriage_year_bounds(ctx)
    assert start == 1850 - MAX_PARENT_AGE + MIN_MARRIAGE_AGE  # From birth (tighter)
    assert end == 1850 + YEAR_MARGIN  # From birth (tighter)

  # === NEW INFERENCES ===

  def test_from_father_birth(self):
    """Father born 1870 -> target born 1885+, married 1900+.

    Target born >= father_birth + MIN_PARENT_AGE = 1885
    Target married >= birth + MIN_MARRIAGE_AGE = 1885 + 15 = 1900
    """
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(),
      father=PersonSearchContext(birth_dates=birth_dates(1870)),
    )
    start, end = infer_marriage_year_bounds(ctx)
    assert start == 1870 + MIN_PARENT_AGE + MIN_MARRIAGE_AGE  # 1900
    assert end is None

  def test_from_father_death(self):
    """Father died 1920 -> target born <= 1921, married <= 1981.

    Target born <= father_death + margin = 1921
    Target married <= birth + MAX_MARRIAGE_AGE = 1921 + 60 = 1981
    """
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(),
      father=PersonSearchContext(death_dates=death_dates(1920)),
    )
    start, end = infer_marriage_year_bounds(ctx)
    assert start is None
    assert end == 1920 + YEAR_MARGIN + MAX_MARRIAGE_AGE  # 1981

  def test_from_mother_birth(self):
    """Mother born 1875 -> target born 1890+, married 1905+."""
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(),
      mother=PersonSearchContext(birth_dates=birth_dates(1875)),
    )
    start, end = infer_marriage_year_bounds(ctx)
    assert start == 1875 + MIN_PARENT_AGE + MIN_MARRIAGE_AGE  # 1905
    assert end is None

  def test_from_mother_death(self):
    """Mother died 1925 -> target born <= 1926, married <= 1986."""
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(),
      mother=PersonSearchContext(death_dates=death_dates(1925)),
    )
    start, end = infer_marriage_year_bounds(ctx)
    assert start is None
    assert end == 1925 + YEAR_MARGIN + MAX_MARRIAGE_AGE  # 1986

  def test_from_spouse_father_birth(self):
    """Spouse's father born 1880 -> spouse born 1895+, married 1910+.

    Spouse born >= spouse_father_birth + MIN_PARENT_AGE = 1895
    Spouse married >= spouse_birth + MIN_MARRIAGE_AGE = 1895 + 15 = 1910
    """
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(),
      spouse_father=PersonSearchContext(birth_dates=birth_dates(1880)),
    )
    start, end = infer_marriage_year_bounds(ctx)
    assert start == 1880 + MIN_PARENT_AGE + MIN_MARRIAGE_AGE  # 1910
    assert end is None

  def test_from_spouse_mother_birth(self):
    """Spouse's mother born 1885 -> spouse born 1900+, married 1915+."""
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(),
      spouse_mother=PersonSearchContext(birth_dates=birth_dates(1885)),
    )
    start, end = infer_marriage_year_bounds(ctx)
    assert start == 1885 + MIN_PARENT_AGE + MIN_MARRIAGE_AGE  # 1915
    assert end is None


class TestInferYearRange:
  """Tests for the main infer_year_range dispatcher."""

  def test_birth_event(self):
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(birth_dates=birth_dates(1900)),
    )
    assert infer_year_range(ctx) == (1900 - YEAR_MARGIN, 1900 + YEAR_MARGIN)

  def test_death_event(self):
    ctx = SearchContext(
      target_event=EventType.DEATH,
      target_role=Role.DECEASED,
      target=PersonSearchContext(death_dates=death_dates(1950)),
    )
    assert infer_year_range(ctx) == (1950 - YEAR_MARGIN, 1950 + YEAR_MARGIN)

  def test_marriage_event(self):
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(birth_dates=birth_dates(1900)),
    )
    assert infer_year_range(ctx) == (1900 + MIN_MARRIAGE_AGE, 1900 + MAX_MARRIAGE_AGE)

  def test_personal_event_returns_none(self):
    ctx = SearchContext(
      target_event=EventType.PERSONAL,
      target_role=Role.CHILD,
      target=PersonSearchContext(birth_dates=birth_dates(1900)),
    )
    assert infer_year_range(ctx) == (None, None)


class TestRealWorldScenarios:
  """Tests based on realistic genealogy scenarios."""

  def test_search_birth_knowing_parents_marriage_age(self):
    """Search for birth when we know parents were at their marriage."""
    # Father age 25 at marriage in 1895 -> father born 1870
    # Mother age 22 at marriage in 1895 -> mother born 1873
    # Target born when parents were 15-50
    # Father: 1885-1920, Mother: 1888-1923
    # Tightest: 1888-1920
    ctx = SearchContext(
      target_event=EventType.BIRTH,
      target_role=Role.CHILD,
      target=PersonSearchContext(),
      father=PersonSearchContext(datestamped_ages=[(25, Date(year=1895))]),
      mother=PersonSearchContext(datestamped_ages=[(22, Date(year=1895))]),
    )
    start, end = infer_birth_year_bounds(ctx)
    assert start == 1873 + MIN_PARENT_AGE  # Mother born 1873, + 15
    assert end == 1870 + MAX_PARENT_AGE  # Father born 1870, + 50

  def test_search_death_knowing_child_birth(self):
    """Search for death when we only know child's birth."""
    # Child born 1920
    # Parent alive at child's birth, dies within 85 years
    ctx = SearchContext(
      target_event=EventType.DEATH,
      target_role=Role.DECEASED,
      target=PersonSearchContext(),
      child=PersonSearchContext(birth_dates=birth_dates(1920)),
    )
    start, end = infer_death_year_bounds(ctx)
    assert start == 1920 - YEAR_MARGIN
    assert end == 1920 + MAX_LIFESPAN - MIN_PARENT_AGE

  def test_search_marriage_knowing_spouse_from_death_record(self):
    """Search for marriage when spouse's age comes from death record."""
    # Target: age 65 at death in 1965 -> born 1900
    # Spouse: age 60 at death in 1970 -> born 1910
    # Marriage: max(1915, 1925) = 1925 to min(1960, 1970) = 1960
    ctx = SearchContext(
      target_event=EventType.MARRIAGE,
      target_role=Role.HUSBAND,
      target=PersonSearchContext(datestamped_ages=[(65, Date(year=1965))]),
      spouse=PersonSearchContext(datestamped_ages=[(60, Date(year=1970))]),
    )
    start, end = infer_marriage_year_bounds(ctx)
    assert start == 1910 + MIN_MARRIAGE_AGE  # Spouse born 1910
    assert end == 1900 + MAX_MARRIAGE_AGE  # Target born 1900
