import time
from urllib.parse import urlencode

import requests

BASE_URL = "https://api.openarchieven.nl/1.1/records"

# Global rate limiting (API limits by IP, not by client instance)
_last_request_time = 0.0
_rate_limit = 0.26  # API allows 4 QPS (0.25s), use 0.26s for safety margin


def _wait_for_rate_limit() -> None:
  global _last_request_time
  elapsed = time.time() - _last_request_time
  if elapsed < _rate_limit:
    time.sleep(_rate_limit - elapsed)
  _last_request_time = time.time()


def search(
  name: str,
  record_type: str | None = None,
  relation_type: str | None = None,
  year_start: int | None = None,
  year_end: int | None = None,
  number_show: int = 50,
  timeout: int = 30,
) -> tuple[str, str]:
  """Search for records. Returns (url, response_body)."""
  _wait_for_rate_limit()

  # Build name query with year range if provided
  # API requires both start and end years, so use bounds for open-ended ranges
  name_query = name
  if year_start and year_end:
    name_query = f"{name} {year_start}-{year_end}"
  elif year_start:
    name_query = f"{name} {year_start}-2100"
  elif year_end:
    name_query = f"{name} 1000-{year_end}"

  params = {
    "name": name_query,
    "number_show": number_show,
    "lang": "nl",
  }
  if record_type:
    params["sourcetype"] = record_type
  if relation_type:
    params["relationtype"] = relation_type

  url = f"{BASE_URL}/search.json?{urlencode(params)}"

  response = requests.get(url, timeout=timeout)
  response.raise_for_status()

  return url, response.text


def show(archive: str, identifier: str, timeout: int = 30) -> tuple[str, str]:
  """Get a single record. Returns (url, response_body)."""
  _wait_for_rate_limit()

  params = {
    "archive": archive,
    "identifier": identifier,
    "lang": "nl",
  }
  url = f"{BASE_URL}/show.json?{urlencode(params)}"

  response = requests.get(url, timeout=timeout)
  response.raise_for_status()

  return url, response.text


def parse_record_url(url: str) -> tuple[str, str]:
  """Extract (archive, identifier) from a URL like https://www.openarchieven.nl/rhl:abc123."""
  parts = url.rstrip("/").split("/")[-1]
  if ":" in parts:
    return tuple(parts.split(":", 1))
  raise ValueError(f"Invalid OpenArchieven URL: {url}")


def build_record_url(archive: str, identifier: str) -> str:
  """Build an OpenArchieven URL from archive and identifier."""
  return f"https://www.openarchieven.nl/{archive}:{identifier}"
