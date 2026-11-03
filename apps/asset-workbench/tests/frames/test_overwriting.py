"""The flow a request with "replace without asking" on is handed takes what the flow takes."""

from __future__ import annotations

import inspect

from asset_workbench.features.frames.build_flow import BuildFlow


def test_every_save_of_the_overwriting_flow_takes_the_flows_own_arguments():
    overwriting = type(BuildFlow.overwriting(None))
    for name, method in inspect.getmembers(overwriting, inspect.isfunction):
        if name.startswith("_"):
            continue
        own = set(inspect.signature(method).parameters)
        flows = set(inspect.signature(getattr(BuildFlow, name)).parameters) - {"overwrite"}
        assert flows <= own, f"{name} drops {sorted(flows - own)}"
