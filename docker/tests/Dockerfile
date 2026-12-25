# The test runner: Linux, the Chromium the browser tests drive, uv and node. The tests run in
# it so the host's antivirus never sees the servers, browsers and files a run makes.
# scripts/affected-tests.py builds it (with the host's root certificates, see there) and
# streams the working tree in; nothing of the repo is mounted.

# The Playwright release in apps/asset-workbench/uv.lock: its browsers are the ones the
# package expects. Raise both together.
FROM mcr.microsoft.com/playwright/python:v1.65.2-noble

# The uv the host runs, so the lockfiles read the same.
COPY --from=ghcr.io/astral-sh/uv:0.13.8 /uv /uvx /usr/local/bin/

# The host's root certificates (all of them, as system-certs trusts them there): the machine
# sits behind a TLS-inspecting scanner whose root only the host knows.
COPY host-roots.pem /usr/local/share/ca-certificates/host-roots.crt
RUN update-ca-certificates

ENV SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
    NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt \
    UV_SYSTEM_CERTS=1 \
    UV_LINK_MODE=copy \
    UV_CACHE_DIR=/cache/uv \
    UV_PYTHON_INSTALL_DIR=/opt/uv-python \
    AW_TEST_PRIORITY=normal

# node for the page's compile and type check, git for what reads history.
RUN apt-get update \
    && apt-get install -y --no-install-recommends nodejs npm git \
    && rm -rf /var/lib/apt/lists/*

# The page's compiler and type checker, at the versions asset-workbench pins
# (src/asset_workbench/ui/pagebuild.py ESBUILD_VERSION, tests/ui/test_types.py
# TYPESCRIPT_VERSION; raise them together): on the PATH, so a run does not fetch them.
RUN npm install -g esbuild@0.28.2 typescript@7.0.2 \
    && esbuild --version && tsc --version

# The e2e tests drive a browser they find on the PATH (tests/conftest.py, find_browser):
# Playwright's own Chromium, under the name they look for.
RUN ln -s /ms-playwright/chromium-*/chrome-linux*/chrome /usr/local/bin/chromium \
    && chromium --version

# Go for apps/workbench-mcp, at the version its go.mod names. Its module and build caches live in
# the cache volume, so a run only fetches what changed. WORKBENCH_MCP_E2E: here its tests start a
# real workbench too (never on the host).
COPY --from=golang:1.27.3-bookworm /usr/local/go /usr/local/go
ENV PATH=/usr/local/go/bin:$PATH     GOPATH=/cache/go     GOMODCACHE=/cache/go/mod     GOCACHE=/cache/go/build     GOFLAGS=-modcacherw     GOTOOLCHAIN=local     WORKBENCH_MCP_E2E=1

# What a run fetches through npx (Redocly and openapi-typescript, for the API's types) is kept
# beside them. npx still asks the registry which version that is.
ENV npm_config_cache=/cache/npm

# The projects' Python (.python-version), so a run does not download it.
RUN uv python install 3.11

WORKDIR /repo
