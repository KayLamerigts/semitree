"""Fuzzy name matching for Dutch names.

Enhanced with CBG (cbgfamilienamen.nl) name variant checking.
"""

from rapidfuzz.distance import Levenshtein

from semitree.core import cbg_client
from semitree.core.models import Name

# Dutch first-letter equivalences (lowercase)
EQUIVALENT_FIRST_LETTERS = [
  {"c", "k"},  # Cornelis/Kornelis, Catharina/Katharina
]


def _first_letters_match(c1: str, c2: str) -> bool:
  """Check if two first letters match, allowing Dutch equivalences."""
  if c1 == c2:
    return True
  for equiv_set in EQUIVALENT_FIRST_LETTERS:
    if c1 in equiv_set and c2 in equiv_set:
      return True
  return False


def _samish_name(name1: str, name2: str, max_distance: int = 3) -> bool:
  n1 = name1.lower().strip()
  n2 = name2.lower().strip()
  if n1 == n2:
    return True
  # First letters must match (with Dutch equivalences)
  if not n1 or not n2 or not _first_letters_match(n1[0], n2[0]):
    return False
  # Length-normalized: allow at most (shorter_len - 1) edits
  shorter_len = min(len(n1), len(n2))
  allowed = min(max_distance, shorter_len - 1)
  return Levenshtein.distance(n1, n2) <= allowed


def _get_first_name_parts(name: Name) -> list[str]:
  """Get all first+second name parts as a list."""
  parts = []
  if name.first:
    parts.extend(name.first.split())
  if name.second:
    parts.extend(name.second.split())
  return parts


def _is_name_subsequence(shorter: list[str], longer: list[str]) -> bool:
  """Check if shorter is a subsequence of longer with fuzzy matching for each part.

  Order must be preserved: ["A", "C"] is subsequence of ["A", "B", "C"],
  but ["C", "A"] is not.
  """
  longer_idx = 0
  for short_part in shorter:
    found = False
    while longer_idx < len(longer):
      if _samish_name(short_part, longer[longer_idx]):
        found = True
        longer_idx += 1
        break
      longer_idx += 1
    if not found:
      return False
  return True


def exact_name_match(name1: Name, name2: Name) -> bool:
  """Check if two names match exactly (case-insensitive, stripped).

  All components must match: first, second, prefix, and last.
  """
  return (
    name1.first.lower().strip() == name2.first.lower().strip()
    and name1.last.lower().strip() == name2.last.lower().strip()
    and (name1.second or "").lower().strip() == (name2.second or "").lower().strip()
    and (name1.prefix or "").lower().strip() == (name2.prefix or "").lower().strip()
  )


def _last_names_match(last1: str, last2: str) -> bool:
  """Check if two last names match, considering CBG variants.

  Enhancement: also checks CBG alternative last names.
  If last1 is "Lamerigts" and last2 is "Lamerichs", this will match
  if CBG says they are variants.
  """
  # Direct match
  if _samish_name(last1, last2):
    return True

  # Check CBG alternatives for last1
  cbg_alts1 = cbg_client.get_alternative_lastnames(last1)
  for alt in cbg_alts1:
    if _samish_name(alt, last2):
      return True

  # Check CBG alternatives for last2
  cbg_alts2 = cbg_client.get_alternative_lastnames(last2)
  for alt in cbg_alts2:
    if _samish_name(alt, last1):
      return True

  return False


def samish_name(name1: Name, name2: Name, last_only: bool = False) -> bool:
  """Check if two names are similar, with fuzzy matching and CBG variants.

  Args:
      name1: First name to compare.
      name2: Second name to compare.
      last_only: If True, only compare last names (useful for parent matching).

  Returns:
      True if names are similar enough to be considered the same person.

  Enhanced: CBG alternatives checked for last name matching.
  """
  # Last name must match (with CBG enhancement)
  if not _last_names_match(name1.last, name2.last):
    return False

  if last_only:
    return True

  # Get all first+second name parts
  parts1 = _get_first_name_parts(name1)
  parts2 = _get_first_name_parts(name2)

  # Both must have at least one name part
  if not parts1 or not parts2:
    return False

  # Shorter must be a subsequence of longer (order preserved)
  if len(parts1) <= len(parts2):
    return _is_name_subsequence(parts1, parts2)
  else:
    return _is_name_subsequence(parts2, parts1)
