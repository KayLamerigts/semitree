"""Query name variants from CBG Familienamen (cbgfamilienamen.nl).

Adapted from V1 kaytree/cbg/api.py with diskcache for V2.
"""

import re
import ssl
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup
from diskcache import Cache

# (prefix, name) tuple - prefix can be "de", "van der", etc. or empty string
NameTuple = tuple[str, str]

# Global cache instance
_cache: Cache | None = None


def _get_cache() -> Cache:
    """Get or create the shared disk cache for CBG data."""
    global _cache
    if _cache is None:
        cache_dir = Path(__file__).parent.parent.parent.parent / "datav2" / "cbg_cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        _cache = Cache(str(cache_dir))
    return _cache


@dataclass
class NameVariants:
    """Name variants result from CBG Familienamen."""

    name: str
    variants: list[NameTuple]  # Explicit variants listed as (prefix, name)
    related_names: list[NameTuple]  # Names from the network table as (prefix, name)


def _is_valid_name(name: str) -> bool:
    """Check if a name is valid (no question marks or other garbage)."""
    if not name:
        return False
    # Filter out names with question marks (CBG uses these for uncertain data)
    if "?" in name:
        return False
    # Filter out names that are just punctuation or too short
    return len(name.strip()) >= 2


def _parse_name_with_prefix(name: str) -> NameTuple:
    """Parse a name into (prefix, name) tuple.

    'Donder, de' -> ('de', 'Donder')  # inverted format from CBG network table
    'Schaek, van der' -> ('van der', 'Schaek')
    'De Donder' -> ('De', 'Donder')  # normal format from CBG variants text
    'van der Schaek' -> ('van der', 'Schaek')
    'Janssen' -> ('', 'Janssen')
    """
    # Handle inverted format: "Donder, de" -> ("de", "Donder")
    if ", " in name:
        parts = name.split(", ", 1)
        if len(parts) == 2:
            return (parts[1], parts[0])

    # Handle normal format: "De Donder" -> ("De", "Donder")
    # Common Dutch prefixes (tussenvoegsels) - ordered longest first
    prefixes = [
        "van der",
        "van de",
        "van den",
        "van het",
        "van 't",
        "de la",
        "in het",
        "in de",
        "in 't",
        "op de",
        "op het",
        "op den",
        "aan de",
        "aan het",
        "uit de",
        "uit het",
        "onder de",
        "over de",
        "von der",
        "von dem",
        "van",
        "von",
        "den",
        "der",
        "het",
        "'t",
        "de",
        "du",
        "la",
        "le",
        "te",
        "ten",
        "ter",
        "op",
        "in",
        "tot",
    ]
    name_lower = name.lower()
    for prefix in prefixes:
        if name_lower.startswith(prefix + " "):
            rest = name[len(prefix) + 1 :]
            # Preserve original case of prefix from the name
            original_prefix = name[: len(prefix)]
            return (original_prefix, rest)

    return ("", name)


def _expand_parenthetical(name: str) -> list[str]:
    """Expand names with parenthetical notes into variants.

    'Lameris (é)' -> ['Lameris', 'Laméris'] (attempts accent variant)
    'Janssen (-)' -> ['Janssen'] (dash means no extra variant)
    """
    match = re.match(r"^(.+?)\s*\(([^)]+)\)\s*$", name)
    if not match:
        return [name]

    base_name = match.group(1).strip()
    note = match.group(2).strip()

    # Dash or similar means "no variant" / "removed"
    if note in ["-", "—", "–"]:
        return [base_name]

    # Single accent character - try to apply it to vowels in the name
    if len(note) == 1 and note in "éèêëáàâäíìîïóòôöúùûü":
        # Find the unaccented version of this character
        accent_map = {
            "é": "e",
            "è": "e",
            "ê": "e",
            "ë": "e",
            "á": "a",
            "à": "a",
            "â": "a",
            "ä": "a",
            "í": "i",
            "ì": "i",
            "î": "i",
            "ï": "i",
            "ó": "o",
            "ò": "o",
            "ô": "o",
            "ö": "o",
            "ú": "u",
            "ù": "u",
            "û": "u",
            "ü": "u",
        }
        base_char = accent_map.get(note, "")
        if base_char:
            # Try replacing the last occurrence of the base char with accented version
            accented = base_name[::-1].replace(base_char, note, 1)[::-1]
            if accented != base_name:
                return [base_name, accented]

    # Unknown note format - just return base name
    return [base_name]


def _fetch_from_cbg(name: str, verbose: bool = False) -> NameVariants | None:
    """Fetch name variants from CBG website."""
    # Extract base name if tuple
    _, base_name = _parse_name_with_prefix(name)

    encoded_name = quote(base_name)
    url = f"https://www.cbgfamilienamen.nl/nfb/detail_naam.php?gba_naam=&nfd_naam={encoded_name}&info=varianten&operator=eq&taal="

    # Skip SSL verification (site has cert issues)
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    req = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; kaytree/0.1)"})

    try:
        with urlopen(req, context=ctx, timeout=10) as response:
            html = response.read().decode("utf-8")
    except Exception as e:
        if verbose:
            print(f"Error fetching CBG data for '{name}': {e}")
        return None

    soup = BeautifulSoup(html, "html.parser")

    # Extract variants from the varianten div
    variants: list[NameTuple] = []
    varianten_div = soup.find("div", id="varianten")
    if varianten_div:
        text = varianten_div.get_text()
        # Look for the variants list after "varianten en/of samenstellingen:"
        match = re.search(r"varianten en/of samenstellingen:\s*(.+?)\.?\s*$", text, re.IGNORECASE)
        if match:
            variants_text = match.group(1)
            for v in variants_text.split(","):
                raw_name = v.strip()
                # Expand parenthetical notes into variants
                for expanded in _expand_parenthetical(raw_name):
                    prefix, base = _parse_name_with_prefix(expanded)
                    if _is_valid_name(base):
                        variants.append((prefix, base))

    # Extract related names from the network table
    related_names: list[NameTuple] = []
    netwerk_table = soup.find("table", id="netwerk")
    if netwerk_table:
        for link in netwerk_table.find_all("a"):
            href = link.get("href", "")
            if "detail_naam.php" in href:
                raw_name = link.get_text().strip()
                # Expand and normalize
                for expanded in _expand_parenthetical(raw_name):
                    prefix, base = _parse_name_with_prefix(expanded)
                    if _is_valid_name(base) and base.lower() != name.lower():
                        related_names.append((prefix, base))

    if not variants and not related_names:
        return None

    return NameVariants(name=name, variants=variants, related_names=related_names)


def get_name_variants(name: str, verbose: bool = False) -> NameVariants | None:
    """Query CBG Familienamen for variants of a family name.

    Results are cached to disk.

    Args:
        name: The family name to look up.
        verbose: If True, print errors to stdout.

    Returns:
        NameVariants with the variants and related names, or None if not found.
    """
    cache = _get_cache()
    cache_key = name.lower()

    # Check cache first
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    # Fetch from CBG website
    result = _fetch_from_cbg(name, verbose=verbose)

    # Cache the result (including None to avoid repeated failed lookups)
    cache.set(cache_key, result)

    return result


def get_alternative_lastnames(lastname: str) -> list[str]:
    """Get all alternative spellings of a lastname as simple strings.

    Args:
        lastname: The family name to look up.

    Returns:
        List of alternative spellings (not including the original).
    """
    result = get_name_variants(lastname)
    if not result:
        return []

    # Combine variants and related names, format as strings
    alternatives: set[str] = set()
    for prefix, name in result.variants + result.related_names:
        if prefix:
            alternatives.add(f"{prefix} {name}")
        else:
            alternatives.add(name)

    # Remove the original name (case-insensitive)
    alternatives = {a for a in alternatives if a.lower() != lastname.lower()}

    return sorted(alternatives)


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python -m semitree.core.cbg_client <lastname>")
        sys.exit(1)

    name = sys.argv[1]
    result = get_name_variants(name, verbose=True)

    if result:
        print(f"Name: {result.name}")
        print(f"Variants: {result.variants if result.variants else '(none)'}")
        print(f"Related: {result.related_names if result.related_names else '(none)'}")
        print(f"\nAlternatives: {get_alternative_lastnames(name)}")
    else:
        print(f"No variants found for '{name}'")
