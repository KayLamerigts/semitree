"""Geocoding with disk-based caching for place names."""

import json
from pathlib import Path

from geopy.extra.rate_limiter import RateLimiter
from geopy.geocoders import Nominatim

# Default cache directory
DEFAULT_CACHE_DIR = Path("data/geocoding-cache")


class GeocodingCache:
  """Geocoder with disk-based caching to avoid repeated API calls."""

  def __init__(self, cache_dir: Path = DEFAULT_CACHE_DIR) -> None:
    self.cache_dir = cache_dir
    self.cache_file = cache_dir / "geocoding.json"
    self.cache: dict[str, tuple[float, float] | None] = {}
    self._load_cache()

    # Initialize geocoder with rate limiting (1 req/sec for Nominatim)
    self.geolocator = Nominatim(user_agent="kaytree-genealogy")
    self.geocode = RateLimiter(self.geolocator.geocode, min_delay_seconds=1.0)

  def _load_cache(self) -> None:
    """Load cached geocoding results from disk."""
    if self.cache_file.exists():
      with open(self.cache_file) as f:
        data = json.load(f)
        # Convert lists back to tuples (JSON doesn't have tuples)
        self.cache = {k: tuple(v) if v else None for k, v in data.items()}

  def _save_cache(self) -> None:
    """Save geocoding results to disk."""
    self.cache_dir.mkdir(parents=True, exist_ok=True)
    with open(self.cache_file, "w") as f:
      # Convert tuples to lists for JSON serialization
      data = {k: list(v) if v else None for k, v in self.cache.items()}
      json.dump(data, f, indent=2)

  def _try_geocode(self, query: str) -> tuple[float, float] | None:
    """Try to geocode a single query string."""
    search = query if "," in query else f"{query}, Netherlands"
    location = self.geocode(search)
    if location:
      return (location.latitude, location.longitude)
    return None

  def get_coordinates(self, place: str) -> tuple[float, float] | None:
    """Get (lat, lon) coordinates for a place name.

    Returns None if the place cannot be geocoded.
    Results are cached to disk to avoid repeated API calls.
    If full name fails and contains " en " or " - ", tries first part only.
    """
    if place in self.cache:
      return self.cache[place]

    # Try full place name first
    coords = self._try_geocode(place)

    # If failed, try first part of combined names
    if coords is None:
      if " en " in place:
        first_part = place.split(" en ")[0].strip()
        coords = self._try_geocode(first_part)
      elif " - " in place:
        first_part = place.split(" - ")[0].strip()
        coords = self._try_geocode(first_part)

    self.cache[place] = coords
    self._save_cache()
    return coords

  def geocode_all(self, places: list[str]) -> dict[str, tuple[float, float] | None]:
    """Geocode multiple places, returning a dict of place -> coordinates."""
    return {place: self.get_coordinates(place) for place in places}
