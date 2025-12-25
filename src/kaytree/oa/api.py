import time
from dataclasses import dataclass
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


@dataclass
class SearchResult:
  docs: list[dict]
  url: str
  params: dict


@dataclass
class ShowResult:
  record: dict
  url: str
  params: dict


def search(
  name: str,
  source_type: str | None = None,
  year_start: int | None = None,
  year_end: int | None = None,
  number_show: int = 50,
  timeout: int = 30,
) -> SearchResult:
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
  if source_type:
    params["sourcetype"] = source_type

  url = f"{BASE_URL}/search.json?{urlencode(params)}"

  response = requests.get(url, timeout=timeout)
  response.raise_for_status()
  data = response.json()

  docs = data.get("response", {}).get("docs", [])
  return SearchResult(docs=docs, url=url, params=params)


def show(archive: str, identifier: str, timeout: int = 30) -> ShowResult:
  _wait_for_rate_limit()

  params = {
    "archive": archive,
    "identifier": identifier,
    "lang": "nl",
  }
  url = f"{BASE_URL}/show.json?{urlencode(params)}"

  response = requests.get(url, timeout=timeout)
  response.raise_for_status()
  data = response.json()

  return ShowResult(record=data, url=url, params=params)


def get_record_from_url(oa_url: str, timeout: int = 30) -> ShowResult:
  archive, identifier = parse_oa_url(oa_url)
  return show(archive, identifier, timeout=timeout)


def parse_oa_url(url: str) -> tuple[str, str]:
  """Extract archive and identifier from an OpenArchieven URL."""
  parts = url.rstrip("/").split("/")[-1]
  if ":" in parts:
    return tuple(parts.split(":", 1))
  raise ValueError(f"Invalid OpenArchieven URL: {url}")


def build_oa_url(archive: str, identifier: str) -> str:
  return f"https://www.openarchieven.nl/{archive}:{identifier}"
