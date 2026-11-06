"""The audit trail's store: ``audit.sqlite3`` and the sink the server installs.

What is recorded is marked in the code with ``workbench_audit``'s ``@audited``; the request
middleware records every request that changes something. See docs/spec/sections/log.md.
"""

from __future__ import annotations

from .sessions import AgentSessions
from .store import FILENAME, AuditLog

__all__ = ["FILENAME", "AgentSessions", "AuditLog"]
