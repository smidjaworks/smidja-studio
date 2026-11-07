# workbench-websearch

A search of the web behind one interface, so a host asks "search" without knowing who answers.
Standard library only: the host keeps the key, records what was asked and says no in its own
words.

```python
from workbench_websearch import SearchFailed, TavilySearch, WebSearch

searcher: WebSearch = TavilySearch(key)
try:
    for result in searcher.search("luna moth", 5):
        print(result.title, result.url, result.passage)
except SearchFailed as failed:
    print("the search failed:", failed.why)  # "HTTP 401" for a refused key
```

- **`WebSearch`**: the interface, `name` (who answers, `tavily`) and
  `search(query, count) -> list[SearchResult]`, best first, raising `SearchFailed`.
- **`SearchResult`**: `title`, `url`, `passage` (a few hundred characters of the page's text),
  `as_dict()`.
- **`SearchFailed`**: a search that did not answer; `why` says so in a few words.
- **`TavilySearch`**: the one provider for now. A search is one POST to `api.tavily.com` with
  the key, so the words of the query leave the computer. `post` sends the request (a test's
  fake; `post_request`, through urllib, when none is given); `timeout` bounds it (20 s).
  A result's title is at most 300 characters, its passage at most 600, whitespace folded;
  an answer that is not a list of results is a failure.

Another provider is a class with a `name` and a `search` that answers `SearchResult`s and
raises `SearchFailed`; nothing else changes for the host.

Tests: `uv run pytest`.
