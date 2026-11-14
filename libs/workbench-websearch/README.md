# workbench-websearch

A search of the web, and reading its pages, behind one interface: a host asks "search" or
"read" without knowing who answers. Each provider is an adapter: **Tavily** (api.tavily.com)
and **smidja-search** (self-hosted: SearXNG finds, Crawl4AI reads; its own project). Standard
library only: the host keeps the keys, records what was asked and says no in its own words.

```python
from workbench_websearch import PROVIDERS, ReadRequest, SearchFailed, SearchRequest

service = PROVIDERS.get("smidja-search").make(key, "http://127.0.0.1:8644")
try:
    for result in service.search(SearchRequest("luna moth", 5, time_range="year")):
        print(result.title, result.url, result.passage)
    [read] = service.read(ReadRequest(("https://example.org/luna",), max_chars=4000))
    print(read.page.text if read.page else read.error.message)
except SearchFailed as failed:
    print(failed.code, failed.why)  # "unreachable", "the search service is not running at ..."
```

## The interface (`search.py`)

- **`SearchRequest`**: `query`, `count` (5), and the options `language` (`en`, `cs`, `en-US`),
  `region` (a two-letter country), `time_range` (`day`, `week`, `month`, `year`),
  `safe_search` (`off`, `moderate`, `strict`). A provider leaves out an option it does not
  honour; it never refuses one.
- **`SearchResult`**: `title`, `url`, `passage` (at most 600 characters, whitespace folded),
  `score` (None when the provider does not rank), `sources` (the engines that found it, may be
  none), `as_dict()`.
- **`ReadRequest`**: `urls`, `max_chars` (all of it when None), `offset` (one address only),
  `excerpt_for` (only the parts about this), `images` (also list each page's pictures).
- **`PageRead`**: one per address, in the order asked, with its **`Page`** (`final_url`, `title`,
  `text` as markdown, `total_chars`, `next_offset` when the text goes on, `images` as
  **`PageImage`**s (`url`, `alt`) when the read asked, `images_more` past those) or its **`ReadError`**
  (`code`: `blocked`, `robots`, `unsupported`, `empty`, `timeout`, `rate_limited`,
  `unavailable`, `failed`; `message`). A page not read never fails the read.
- **`ImageRequest`**: `urls`, `max_side` (the provider's own limit when None). **`ImageFetch`**:
  one per address, in the order asked, with its **`FetchedImage`** (`final_url`, `media_type`,
  `width`, `height`, `data` as bytes) or its `ReadError`.
- **`Capabilities`**: the `options` a provider honours, whether it `reads`, reads on from an
  `offset`, and answers an `excerpt`; whether a read lists `images`, and whether it `fetches`
  pictures.
- **`SearchFailed`** (and **`ReadFailed`**, for a read): `code` (`unreachable`, `unauthorized`,
  `rate_limited`, `unavailable`, `invalid`, `timeout`, `failed`), `why` in a few words,
  `retry_after` seconds when the provider said.
- **`Health`**: `status` (`ok`, `degraded`, `down`), `detail`, `reads`, `fetches`.
- **Protocols**: `WebSearch` (`name`, `capabilities`, `search`), `PageReader` (`read`), and
  `SearchService`, both plus `check() -> Health`, which never raises. `ImageFetcher`
  (`fetch_images`) is a provider that fetches pictures; ask `capabilities.fetches` first.

## The providers

| | Tavily (`TavilySearch(key)`) | smidja-search (`SmidjaSearch(address, key)`) |
|---|---|---|
| search | `POST /search` | `POST {address}/v1/search` |
| read | `POST /extract`, cut and paged here | `POST {address}/v1/read`, at most 5 addresses |
| pictures | a read lists them (`include_images`, addresses only); fetches none | a read lists them with their words; `POST {address}/v1/image` fetches, at most 3 addresses, written again as PNG or JPEG |
| check | `GET /usage` (no search spent) | `GET {address}/v1/health`, with the key |
| options | all four; a region as Tavily's country name (a short table, others left out), a language as its two letters, safe search on unless `off` | all four, field for field; `week` is sent as `month` |
| the query | leaves the computer | stays with the service (which asks the engines) |
| failures | 401/403, 429, 432/433 (plan limits), 5xx | the service's codes (`auth.invalid`, `search.rate_limited`, `deadline.exceeded`, ...); not running is `unreachable`, "the search service is not running at {address}" |

`post` and `get` send the requests (`transport.post_request`/`get_request`, through urllib,
unless a test gives its fake); `timeout` bounds each (20 s for Tavily, 30 s for smidja-search,
which is told to answer two seconds sooner with what it finished).

`PROVIDERS` lists both, Tavily first (the default): `get(id)`, `ids()`, `described()` (what a
settings page draws: `needs_key`, `needs_address`, `default_address`, `sends_queries_away`;
`needs_key` is whether it cannot be asked without a key, true for Tavily and false for
smidja-search, whose key is the service's own choice),
and `make(key, address)` for each.

## Adding a provider

A class with `name`, `capabilities`, `search`, `read` and `check` answering the shapes above
(a provider that cannot read says `reads=False` and raises `ReadFailed("...", "unavailable")`);
a `SearchProvider` row in `providers.py`; a row in `tests/test_contract.py`'s `ADAPTERS`, which
holds every provider to the interface; its own tests for what it sends. Nothing changes for
the host.

Tests: `uv run pytest` (in Docker: `python scripts/docker_tests.py libs/workbench-websearch`).
