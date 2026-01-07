import json
import time
from pathlib import Path
from urllib.parse import urlencode

import requests
from diskcache import Cache

BASE_URL = "https://api.openarchieven.nl/1.1/records"
MAX_RETRIES = 3
RETRY_DELAY = 1.0  # seconds between retries

# Global rate limiting (API limits by IP, not by client instance)
RATE_LIMIT = 0.26  # API allows 4 QPS (0.25s), add 0.01s buffer
_last_request_time = 0.0

# Persistent disk cache for API responses
_cache: Cache | None = None


def _get_cache() -> Cache:
  """Get or create the shared disk cache."""
  global _cache
  if _cache is None:
    cache_dir = Path(__file__).parent.parent.parent.parent / ".cache" / "oa_api"
    _cache = Cache(str(cache_dir))
  return _cache


def _wait_for_rate_limit() -> None:
  """Apply rate limiting for real API requests."""
  global _last_request_time
  elapsed = time.time() - _last_request_time
  if elapsed < RATE_LIMIT:
    time.sleep(RATE_LIMIT - elapsed)
  _last_request_time = time.time()


def _fetch_and_parse(url: str, timeout: int) -> tuple[dict | None, bool]:
  """Fetch URL and parse JSON response with caching and retry logic.

  Returns (parsed_dict_or_None, from_cache) where from_cache indicates if result was cached.
  Successful responses are cached; failures are not cached (will be retried next run).
  """
  cache = _get_cache()

  # Check cache first - no rate limiting needed for cached responses
  cached = cache.get(url)
  if cached is not None:
    return cached, True  # Cache hit

  # Cache miss - fetch from API with rate limiting and retries
  for attempt in range(MAX_RETRIES):
    _wait_for_rate_limit()
    try:
      response = requests.get(url, timeout=timeout)
      response.raise_for_status()
    except requests.exceptions.HTTPError as e:
      status = e.response.status_code if e.response is not None else 0
      if 400 <= status < 500:
        # Client errors (400, 404, 410 Gone, etc.) - don't retry, record is gone/invalid
        print(f"    [api] HTTP {status} (permanent): {url}")
        return None, False
      # Server errors (5xx) - retry
      if attempt < MAX_RETRIES - 1:
        print(f"    [api] HTTP {status}, retrying ({attempt + 1}/{MAX_RETRIES})...")
        time.sleep(RETRY_DELAY)
        continue
      print(f"    [api] HTTP {status} after {MAX_RETRIES} retries: {url}")
      return None, False
    except requests.exceptions.RequestException as e:
      # Network errors, timeouts, etc. - retry
      if attempt < MAX_RETRIES - 1:
        print(f"    [api] Request error, retrying ({attempt + 1}/{MAX_RETRIES}): {e}")
        time.sleep(RETRY_DELAY)
        continue
      print(f"    [api] Request error after {MAX_RETRIES} retries: {url} - {e}")
      return None, False

    text = response.text
    if not text or not text.strip():
      if attempt < MAX_RETRIES - 1:
        print(f"    [api] Empty response, retrying ({attempt + 1}/{MAX_RETRIES})...")
        time.sleep(RETRY_DELAY)
        continue
      print(f"    [api] Empty response after {MAX_RETRIES} retries: {url}")
      return None, False

    try:
      result = json.loads(text)
      # Cache successful responses (never expires - historical data)
      cache.set(url, result)
      return result, False  # Cache miss (fresh fetch)
    except json.JSONDecodeError as e:
      if attempt < MAX_RETRIES - 1:
        print(f"    [api] Invalid JSON, retrying ({attempt + 1}/{MAX_RETRIES}): {e}")
        time.sleep(RETRY_DELAY)
        continue
      print(f"    [api] Invalid JSON after {MAX_RETRIES} retries: {url} - {e}")
      return None, False

  return None, False


def search(
  name: str,
  record_type: str | None = None,
  event_type: str | None = None,
  relation_type: str | None = None,
  year_start: int | None = None,
  year_end: int | None = None,
  eventplace: str | None = None,
  start: int = 0,
  number_show: int = 100,
  timeout: int = 30,
) -> tuple[str, dict | None, bool]:
  """Search for a single page of records. Returns (url, data, from_cache)."""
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
    "start": start,
    "lang": "nl",
  }
  if record_type:
    params["sourcetype"] = record_type
  if event_type:
    params["eventtype"] = event_type
  if relation_type:
    params["relationtype"] = relation_type
  if eventplace:
    params["eventplace"] = eventplace

  url = f"{BASE_URL}/search.json?{urlencode(params)}"
  data, from_cache = _fetch_and_parse(url, timeout)

  return url, data, from_cache


MAX_PAGES = 10  # Stop pagination after 10 pages (1000 results) - query too broad


def search_all(
  name: str,
  record_type: str | None = None,
  event_type: str | None = None,
  relation_type: str | None = None,
  year_start: int | None = None,
  year_end: int | None = None,
  eventplace: str | None = None,
  timeout: int = 30,
) -> tuple[list[tuple[str, dict, bool]], bool]:
  """Search for records with pagination.

  Returns (results, hit_limit) where:
  - results: list of (url, data, from_cache) tuples
  - hit_limit: True if pagination stopped due to MAX_PAGES limit (query too broad)
  """
  page_size = 100
  results: list[tuple[str, dict, bool]] = []
  start = 0

  while True:
    url, data, from_cache = search(
      name=name,
      record_type=record_type,
      event_type=event_type,
      relation_type=relation_type,
      year_start=year_start,
      year_end=year_end,
      eventplace=eventplace,
      start=start,
      number_show=page_size,
      timeout=timeout,
    )

    if data is None:
      # Empty/invalid response, stop pagination
      break

    results.append((url, data, from_cache))
    docs = data.get("response", {}).get("docs", [])

    if len(docs) < page_size:
      break

    # Stop if we've hit the page limit (query too broad)
    if len(results) >= MAX_PAGES:
      return results, True

    start += page_size

  return results, False


def show(archive: str, identifier: str, timeout: int = 30) -> tuple[str, dict | None, bool]:
  """Get a single record. Returns (url, data, from_cache)."""
  params = {
    "archive": archive,
    "identifier": identifier,
    "lang": "nl",
  }
  url = f"{BASE_URL}/show.json?{urlencode(params)}"
  data, from_cache = _fetch_and_parse(url, timeout)

  return url, data, from_cache


def parse_record_url(url: str) -> tuple[str, str]:
  """Extract (archive, identifier) from a URL like https://www.openarchieven.nl/rhl:abc123."""
  parts = url.rstrip("/").split("/")[-1]
  if ":" in parts:
    return tuple(parts.split(":", 1))
  raise ValueError(f"Invalid OpenArchieven URL: {url}")


def build_record_url(archive: str, identifier: str) -> str:
  """Build an OpenArchieven URL from archive and identifier."""
  return f"https://www.openarchieven.nl/{archive}:{identifier}"
