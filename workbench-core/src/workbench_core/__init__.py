"""Server scaffolding shared by asset-workbench and sprite-workbench."""

from __future__ import annotations

from .jsonstore import read_list, write_atomic, write_list
from .middleware import LOCAL_HOSTS, install_middleware
from .server import LocalServer, serve

__all__ = [
    "LOCAL_HOSTS",
    "LocalServer",
    "install_middleware",
    "read_list",
    "serve",
    "write_atomic",
    "write_list",
]
