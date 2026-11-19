"""The localhost server scaffolding asset-workbench serves on."""

from __future__ import annotations

from .jsonstore import JsonFile, read_json, write_atomic, write_atomic_bytes
from .middleware import LOCAL_HOSTS, install_middleware
from .server import LocalServer, serve

__all__ = [
    "LOCAL_HOSTS",
    "JsonFile",
    "LocalServer",
    "install_middleware",
    "read_json",
    "serve",
    "write_atomic",
    "write_atomic_bytes",
]
